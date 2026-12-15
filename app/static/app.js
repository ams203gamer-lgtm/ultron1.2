const $ = id => document.getElementById(id);
const token = () => localStorage.getItem("ultron_token") || "";
function headers(json=true){const h={"X-ULTRON-TOKEN":token()};if(json)h["Content-Type"]="application/json";return h}
async function api(path,opts={}){const res=await fetch(path,{...opts,headers:{...headers(!(opts.body instanceof FormData)),...(opts.headers||{})}});const data=await res.json().catch(()=>({detail:res.statusText}));if(!res.ok)throw new Error(data.detail||"Request failed");return data}
function addMessage(text,who="bot",html=false){const row=document.createElement("div");row.className="msg-row "+(who==="user"?"user":"bot");const avatar=document.createElement("div");avatar.className="avatar "+(who==="user"?"user-avatar":"");avatar.textContent=who==="user"?"Y":"U";const content=document.createElement("div");content.className="msg-content";const meta=document.createElement("div");meta.className="msg-meta";meta.textContent=(who==="user"?"YOU":"ULTRON")+"  •  NOW";const body=document.createElement("div");body.className="msg-text";if(html)body.innerHTML=text;else body.textContent=text;content.append(meta,body);row.append(avatar,content);$("chatlog").append(row);$("chatlog").scrollTop=$("chatlog").scrollHeight;return body}
function setStatus(text,online=false){$("statusText").textContent=text;$("stateDot").style.background=online?"#62e6ae":"#ff3a51";$("stateDot").style.boxShadow=online?"0 0 12px #62e6ae":"0 0 12px #ff3048"}
async function connect(){localStorage.setItem("ultron_token",$("token").value.trim());try{await api("/api/status");setStatus("SECURE LINK ESTABLISHED",true);$("connectionHint").textContent="Connection established. Token saved in this browser."}catch(e){setStatus("LINK ERROR");$("connectionHint").textContent=e.message}}
$("saveToken").onclick=connect;$("settingsBtn").onclick=()=>{$("settingsPanel").hidden=!$("settingsPanel").hidden};$("closeSettings").onclick=()=>$("settingsPanel").hidden=true;if(token())$("token").value=token();

// Prevent ULTRON's microphone listeners from hearing its own text-to-speech audio.
let ttsSpeaking=false, ttsAudio=null, ttsResumeTimer=null;
function pauseListeningForSpeech(){
  clearTimeout(ttsResumeTimer);
  // Keep command recognition running while ULTRON speaks so "Stop ULTRON"
  // can interrupt TTS. Only pause the standby wake-word listener.
  if(!awake&&typeof wakeRecognition!=="undefined"&&wakeRecognition){
    const r=wakeRecognition;wakeRecognition=null;wakeActive=false;
    try{r.stop()}catch(_){}
  }
}
function resumeListeningAfterSpeech(){
  clearTimeout(ttsResumeTimer);
  ttsResumeTimer=setTimeout(()=>{
    if(typeof awake!=="undefined"&&awake&&!commandRecognition)startVoiceCommand();
    else if(typeof awake!=="undefined"&&!awake)beginWakeListening();
  },700);
}
async function speak(text){
  ttsSpeaking=true;
  pauseListeningForSpeech();
  // Start a fresh one-shot listener during TTS so STOP ULTRON can interrupt.
  if(awake&&!commandRecognition)setTimeout(startVoiceCommand,250);
  try{
    const r=await fetch("/api/speak",{method:"POST",headers:headers(),body:JSON.stringify({message:text})});
    if(!r.ok)throw new Error("Speech request failed");
    const u=URL.createObjectURL(await r.blob());
    const a=new Audio(u);ttsAudio=a;
    await new Promise(resolve=>{
      const finish=()=>{URL.revokeObjectURL(u);if(ttsAudio===a)ttsAudio=null;resolve()};
      a.onended=finish;a.onpause=finish;a.onerror=finish;
      a.play().catch(finish);
    });
  }catch(_){}
  finally{ttsSpeaking=false;resumeListeningAfterSpeech()}
}
function showResults(results){if(!results.length)return "No results found.";return results.map(r=>`<div class="result-item"><a href="${escapeAttr(r.url)}" target="_blank" rel="noopener">${escapeHtml(r.title||"Untitled result")}</a><p>${escapeHtml(r.snippet||"")}</p></div>`).join("")}
function escapeHtml(s){return String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}function escapeAttr(s){return escapeHtml(s).replace(/`/g,"&#96;")}
function showOpenWebsiteButton(url,label){
  const body=addMessage("Tap the button below to open "+label+" in a new browser tab.");
  const button=document.createElement("button");
  button.type="button";
  button.className="quick";
  button.textContent="OPEN "+label.toUpperCase();
  button.addEventListener("click",()=>window.open(url,"_blank","noopener,noreferrer"));
  body.appendChild(button);
}
async function runSearch(q){const d=await api("/api/research",{method:"POST",body:JSON.stringify({query:q})});addMessage(showResults(d.results),"bot",true)}
async function waitForCompanionCommand(id){
  for(let i=0;i<20;i++){
    await new Promise(resolve=>setTimeout(resolve,1500));
    const state=await api("/api/companion/commands/"+encodeURIComponent(id));
    if(state.status==="completed"){addMessage("Windows companion: "+(state.message||"Action completed."));return}
    if(state.status==="failed"){addMessage("Windows companion error: "+(state.message||"Action failed."));return}
  }
  addMessage("The command is still waiting. Check that your Windows companion is running.");
}
async function runNaturalPcCommand(text){
 const match=text.match(/^(?:please\\s+)?(?:open|launch|start)\\s+(?:the\\s+)?(notepad|calculator|calc|file explorer|explorer)(?:\\s+on\\s+my\\s+(?:windows\\s+)?(?:laptop|pc|computer))?[.! ]*$/i);
 if(!match)return false;
 const requested=match[1].toLowerCase();
 const app=requested==="calculator"||requested==="calc"?"calc.exe":requested==="file explorer"||requested==="explorer"?"explorer.exe":"notepad.exe";
 const label=app==="notepad.exe"?"Notepad":app==="calc.exe"?"Calculator":"File Explorer";
 addMessage(text,"user");
 if(!window.confirm("Allow ULTRON to open "+label+" on your paired Windows laptop?")) {
  addMessage("Cancelled. No Windows command was sent.");
  return true;
 }
 try{
  const queued=await api("/api/companion/commands",{method:"POST",body:JSON.stringify({action:"open_app",app})});
  addMessage(label+" launch request queued. Waiting for your Windows companion…");
  await waitForCompanionCommand(queued.command_id);
 }catch(error){
  addMessage("Could not send the Windows command: "+error.message);
 }
 return true;
}
async function runCommand(raw){const first=raw.trim();
 if(await runNaturalPcCommand(first))return true;
 if(/^(?:please\s+)?(?:open|go to|launch|visit)\s+(?:www\.)?youtube(?:\.com)?(?:\/.*)?[.! ]*$/i.test(first)){
  addMessage(first,"user");
  showOpenWebsiteButton("https://www.youtube.com/","YouTube");
  return true;
 }
 const space=first.indexOf(" ");const cmd=(space<0?first:first.slice(0,space)).toLowerCase();const arg=space<0?"":first.slice(space+1).trim();
 if(cmd==="/learn"){if(!arg)throw Error("Usage: /learn topic to research and save");addMessage("Researching and saving knowledge: "+arg,"user");const d=await api("/api/research/learn",{method:"POST",body:JSON.stringify({query:arg,max_results:8})});const lines=(d.sources||[]).map((s,i)=>(i+1)+". "+(s.title||"Untitled")+"\\n"+s.url+"\\n"+(s.snippet||"")).join("\\n\\n");addMessage("ULTRON KNOWLEDGE EXPANSION\\nSaved: "+d.stored.saved+" | Updated: "+d.stored.updated+" | Skipped: "+d.stored.skipped+"\\n\\n"+lines+"\\n\\n"+d.note);return true}
 if(cmd==="/knowledge"){const d=await api("/api/knowledge");addMessage("ULTRON KNOWLEDGE BASE\\nRecords: "+d.documents+"\\nLast research: "+(d.last_research_at||"Never")+"\\nTopics: "+(d.topics||[]).map(x=>x.topic+" ("+x.count+")").join(", "));return true}
 if(cmd==="/search"){if(!arg)throw Error("Usage: /search your search terms");addMessage("Searching the web for: "+arg,"user");await runSearch(arg);return true}
 if(cmd==="/open"){if(!arg)throw Error("Usage: /open notepad.exe");addMessage("Open app: "+arg,"user");const d=await api("/api/action/open-app",{method:"POST",body:JSON.stringify({app:arg})});addMessage(d.message||"App launch request completed.");return true}
 if(cmd==="/pcapproved"){if(!arg)throw Error("Usage: /pcapproved visual studio code");if(!confirm("Open this approved tool on your Windows PC?\\n"+arg))return true;const q=await api("/api/desktop/open-app",{method:"POST",body:JSON.stringify({app:arg})});addMessage(await waitDesktopCommand(q.command_id));return true}
 if(cmd==="/pcopen"){if(!arg)throw Error("Usage: /pcopen notepad.exe");if(!confirm("Allow ULTRON to open "+arg+" on your paired Windows laptop?"))return true;addMessage("Requesting Windows app launch: "+arg,"user");const d=await api("/api/companion/commands",{method:"POST",body:JSON.stringify({action:"open_app",app:arg})});addMessage("Windows command queued. Waiting for your companion…");await waitForCompanionCommand(d.command_id);return true}
 if(cmd==="/pcvscode"){if(!confirm("Open Visual Studio Code with the authorized folder E:\\downloads\\test?"))return true;addMessage("Requesting VS Code on Windows: E:\\downloads\\test","user");const d=await api("/api/companion/commands",{method:"POST",body:JSON.stringify({action:"open_vscode"})});addMessage("VS Code command queued. Waiting for your companion…");await waitForCompanionCommand(d.command_id);return true}
 if(cmd==="/pcurl"){if(!arg)throw Error("Usage: /pcurl https://example.com");if(!confirm("Open this website on your paired Windows laptop?\\n"+arg))return true;addMessage("Requesting website open on Windows: "+arg,"user");const d=await api("/api/companion/commands",{method:"POST",body:JSON.stringify({action:"open_url",url:arg})});addMessage("Windows command queued. Waiting for your companion…");await waitForCompanionCommand(d.command_id);return true}
 if(cmd==="/files"){const d=await api("/api/files");addMessage("Workspace files:\n"+JSON.stringify(d.items,null,2));return true}
 if(cmd==="/growth"){const d=await api("/api/youtube/growth-playbook");addMessage("ULTRON YOUTUBE GROWTH LAB\n\nMonetization thresholds:\n"+JSON.stringify(d.monetization_thresholds,null,2)+"\n\n30-day experiment:\n"+(d.recommended_experiment.workflow||[]).map((x,i)=>(i+1)+". "+x).join("\n")+"\n\nPolicy guardrails:\n"+(d.policy_guardrails||[]).map(x=>"• "+x).join("\n")+"\n\nThis is evidence-based guidance, not a monetization guarantee.");return true}
 if(cmd==="/short"){const parts=arg.split("|").map(x=>x.trim());if(!parts[0]||!parts[1])throw Error("Usage: /short videos/source.mp4 | exports/short.mp4 | optional-captions.srt");const d=await api("/api/video/short",{method:"POST",body:JSON.stringify({input:parts[0],output:parts[1],captions:parts[2]||null})});addMessage("Video render result:\n"+JSON.stringify(d,null,2));return true}
 return false}

async function askAboutScreen(){
  const question=window.prompt("What should ULTRON look for on your shared screen?","Explain what is on my screen and help me with it.");
  if(question===null)return;
  if(!navigator.mediaDevices?.getDisplayMedia)throw new Error("Screen capture is not supported in this browser.");
  const stream=await navigator.mediaDevices.getDisplayMedia({video:{frameRate:1},audio:false});
  try{
    const track=stream.getVideoTracks()[0];
    const image=new ImageCapture(track);
    const bitmap=await image.grabFrame();
    const canvas=document.createElement("canvas");
    canvas.width=bitmap.width;canvas.height=bitmap.height;
    canvas.getContext("2d").drawImage(bitmap,0,0);
    const blob=await new Promise(resolve=>canvas.toBlob(resolve,"image/jpeg",0.82));
    if(!blob)throw new Error("Could not capture the selected screen.");
    const file=new File([blob],"ultron-screen.jpg",{type:"image/jpeg"});
    addMessage("Analyze the screen I selected.","user");
    const form=new FormData();form.append("file",file);form.append("question",question);
    const d=await api("/api/vision",{method:"POST",body:form});
    addMessage(d.analysis);
  }finally{stream.getTracks().forEach(track=>track.stop())}
}
$("screenQuick").onclick=async()=>{try{await askAboutScreen()}catch(e){addMessage("Screen analysis: "+e.message)}};

async function analyzeImage(file){if(!file)throw Error("Choose an image first.");const form=new FormData();form.append("file",file);const d=await api("/api/vision",{method:"POST",body:form});addMessage("Image analysis:\n"+d.analysis);}

async function waitDesktopCommand(id){
  for(let i=0;i<30;i++){
    await new Promise(resolve=>setTimeout(resolve,1500));
    const d=await api("/api/desktop/command/"+encodeURIComponent(id));
    if(d.status==="completed")return d.message||"Completed.";
    if(d.status==="failed")throw new Error(d.message||"Windows companion action failed.");
  }
  throw new Error("Still waiting for Windows companion. Make sure it is running.");
}
$("desktopSetupBtn").onclick=()=>{$("desktopSetup").hidden=!$("desktopSetup").hidden};
$("closeDesktopSetup").onclick=()=>{$("desktopSetup").hidden=true};
$("scanTools").onclick=async()=>{
  $("desktopSetupHint").textContent="Scanning your Windows PC…";
  try{
    const queued=await api("/api/desktop/scan",{method:"POST",body:JSON.stringify({})});
    const raw=await waitDesktopCommand(queued.command_id);
    const data=JSON.parse(raw);
    $("detectedTools").textContent="Detected: "+(data.installed_tools||[]).join(", ")+(data.approved_tools?.length?" | Already approved: "+data.approved_tools.join(", "):"");
    const choices=$("toolChoices");
    choices.replaceChildren();
    const previouslyApproved=new Set(data.approved_tools||[]);
    for(const name of data.installed_tools||[]){
      const label=document.createElement("label");label.className="tool-choice";
      const checkbox=document.createElement("input");checkbox.type="checkbox";checkbox.value=name;
      checkbox.checked=previouslyApproved.has(name);
      const text=document.createElement("span");text.textContent=name;
      label.append(checkbox,text);choices.append(label);
    }
    if(data.folders?.length)$("approvedFolders").value=data.folders.join("\n");
    $("desktopSetupHint").textContent="Review the detected tools, choose what ULTRON may use, and save.";
  }catch(e){$("desktopSetupHint").textContent=e.message}
};
$("saveDesktopAccess").onclick=async()=>{
  const folders=$("approvedFolders").value.split(/\r?\n/).map(x=>x.trim()).filter(Boolean);
  const tools=Array.from($("toolChoices").querySelectorAll("input:checked")).map(x=>x.value.toLowerCase());
  $("desktopSetupHint").textContent="Sending permissions to your Windows companion…";
  try{
    const queued=await api("/api/desktop/access",{method:"POST",body:JSON.stringify({folders,tools})});
    $("desktopSetupHint").textContent=await waitDesktopCommand(queued.command_id);
  }catch(e){$("desktopSetupHint").textContent=e.message}
};


async function submitLocalDesktopAction(endpoint,payload,label){
  const hint=$("localActionHint");
  hint.textContent=label+" — sending request to your Windows companion…";
  try{
    const queued=await api(endpoint,{method:"POST",body:JSON.stringify(payload)});
    const result=await waitDesktopCommand(queued.command_id);
    hint.textContent=label+" result received.";
    return result;
  }catch(error){
    hint.textContent=error.message;
    throw error;
  }
}
$("readLocalFile").onclick=async()=>{
  const path=$("localFilePath").value.trim();
  if(!path){$("localActionHint").textContent="Enter a full Windows file path.";return}
  try{
    const content=await submitLocalDesktopAction("/api/desktop/file/read",{path},"Read file");
    $("localFileContent").value=content;
    addMessage("Read approved local file: "+path);
  }catch(error){addMessage("File read failed: "+error.message)}
};
$("saveLocalFile").onclick=async()=>{
  const path=$("localFilePath").value.trim();
  if(!path){$("localActionHint").textContent="Enter a full Windows file path.";return}
  if(!confirm("Send this file content to your Windows companion? A second confirmation will appear on Windows before it writes."))return;
  try{
    const result=await submitLocalDesktopAction("/api/desktop/file/write",{path,content:$("localFileContent").value},"Save file");
    addMessage(result);
  }catch(error){addMessage("File save failed: "+error.message)}
};
$("runLocalCode").onclick=async()=>{
  const path=$("localFilePath").value.trim(),language=$("runLanguage").value;
  if(!path){$("localActionHint").textContent="Enter the code file path first.";return}
  if(!confirm("Ask your Windows companion to run this "+language+" file? Windows will ask you again before execution."))return;
  try{
    const result=await submitLocalDesktopAction("/api/desktop/code/run",{path,language},"Run "+language);
    addMessage("Code execution result:\n"+result);
  }catch(error){addMessage("Code execution failed: "+error.message)}
};

async function send(){const input=$("message");const msg=input.value.trim();if(!msg)return;input.value="";try{if(await runCommand(msg))return}catch(e){addMessage("Action error: "+e.message);return}addMessage(msg,"user");const typing=addMessage("PROCESSING…");typing.classList.add("typing");try{const d=await api("/api/chat",{method:"POST",body:JSON.stringify({message:msg})});typing.textContent=d.reply;typing.classList.remove("typing");speak(d.reply)}catch(e){typing.textContent="Error: "+e.message;typing.classList.remove("typing")}}
$("send").onclick=send;$("message").addEventListener("keydown",e=>{if(e.key==="Enter"&&!e.shiftKey){e.preventDefault();send()} });
document.querySelectorAll(".quick[data-command]").forEach(b=>b.onclick=()=>{$("message").value=b.dataset.command;$ ("message").focus()});
$("attachBtn").onclick=()=>$ ("imageFile").click();$("cameraQuick").onclick=async()=>{try{const stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:"environment"},audio:false});const v=document.createElement("video");v.autoplay=true;v.playsInline=true;v.srcObject=stream;await v.play();const body=addMessage("Camera active. Capturing an image…");await new Promise(r=>setTimeout(r,900));const c=document.createElement("canvas");c.width=v.videoWidth;c.height=v.videoHeight;c.getContext("2d").drawImage(v,0,0);stream.getTracks().forEach(t=>t.stop());const blob=await new Promise(r=>c.toBlob(r,"image/jpeg",.88));body.textContent="Analyzing camera image…";const f=new File([blob],"ultron-camera.jpg",{type:"image/jpeg"});const form=new FormData();form.append("file",f);const d=await api("/api/vision",{method:"POST",body:form});body.textContent=d.analysis}catch(e){addMessage("Camera/vision error: "+e.message)}};
$("imageFile").onchange=async e=>{const f=e.target.files[0];if(!f)return;addMessage("Analyze attached image: "+f.name,"user");try{await analyzeImage(f)}catch(err){addMessage("Vision error: "+err.message)}e.target.value=""};
let awake=false, manualConsoleOpen=false, wakeRecognition=null, wakeActive=false, commandRecognition=null, restartWakeTimer=null, commandRestartTimer=null;
function showManualConsole(){manualConsoleOpen=true;$ ("composerWrap").hidden=false;$ ("quickActions").hidden=false;$ ("chatlog").hidden=false;$ ("message").focus();}
function hideManualConsole(){manualConsoleOpen=false;$ ("composerWrap").hidden=true;$ ("quickActions").hidden=true;$ ("chatlog").hidden=true;}
function stopUltron(){
  clearTimeout(commandRestartTimer);
  clearTimeout(restartWakeTimer);
  if(ttsAudio){try{ttsAudio.pause();ttsAudio.currentTime=0}catch(_){}}
  setStandby();
}
function setStandby(){
  awake=false;
  if(commandRecognition){try{commandRecognition.stop()}catch(_){}}
  commandRecognition=null;
  hideManualConsole();
  $("wakeTitle").textContent="ULTRON IS STANDBY";
  $("wakeHint").textContent="Wake-word monitoring: say “ULTRON WAKE UP”, or click the orb to type.";
  $("wakeOrb").classList.remove("is-awake");
  setStatus("LISTENING FOR WAKE WORD");
  beginWakeListening();
}
function activateUltron(){
  if(awake)return;
  awake=true;
  if(wakeRecognition){try{wakeRecognition.stop()}catch(_){}}
  wakeRecognition=null;wakeActive=false;
  $("wakeOrb").classList.remove("is-listening");
  $("wakeOrb").classList.add("is-awake");
  $("wakeTitle").textContent="ULTRON IS AWAKE";
  $("wakeHint").textContent=manualConsoleOpen?"Voice command mode active. Type or speak your request.":"Wake phrase detected. Listening for your command.";
  setStatus("ULTRON AWAKE",true);
  speak("I am awake. How may I assist you?");
}
function startVoiceCommand(){
  if(!awake)return;
  const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
  if(!SR){$("wakeHint").textContent="Speech recognition is not supported in this browser. Click the orb to type.";return}
  if(commandRecognition)return;
  const r=new SR();commandRecognition=r;r.lang="en-IN";r.continuous=false;r.interimResults=true;
  let receivedCommand=false;
  r.onstart=()=>{if(awake&&!ttsSpeaking)$("wakeHint").textContent="Listening for your command now. Speak clearly…"};
  r.onresult=e=>{
    let phrase="";
    for(let i=e.resultIndex;i<e.results.length;i++){
      const transcript=e.results[i][0].transcript.trim();
      if(e.results[i].isFinal&&transcript)phrase=transcript;
    }
    if(!phrase)return;
    if(/^(?:please\s+)?stop[\s,.-]*ultron[.! ]*$/i.test(phrase)||/^(?:please\s+)?ultron[\s,.-]*(?:stop|go to sleep|sleep|stand by|standby)[.! ]*$/i.test(phrase)){receivedCommand=true;stopUltron();return;}
    // Ignore ULTRON's own voice and other speech during TTS; only stop is actionable.
    if(ttsSpeaking)return;
    receivedCommand=true;
    $("wakeHint").textContent="I heard: “"+phrase+"”. Processing…";
    $("message").value=phrase;
    send().finally(()=>{
      if(awake&&!ttsSpeaking){
        commandRecognition=null;
        $("wakeHint").textContent="ULTRON is awake. Speak another command.";
        startVoiceCommand();
      }
    });
  };
  r.onerror=e=>{
    if(commandRecognition===r)commandRecognition=null;
    if(!awake)return;
    if(e.error==="not-allowed"||e.error==="service-not-allowed"){
      $("wakeHint").textContent="Microphone access is blocked. Allow microphone access for this site in Edge, then reload.";
      setStatus("MICROPHONE PERMISSION NEEDED");
    }else if(e.error==="no-speech"){
      $("wakeHint").textContent="I didn't hear anything. Listening again…";
    }else{
      $("wakeHint").textContent="Voice recognition error: "+e.error+". Retrying…";
    }
  };
  r.onend=()=>{
    if(commandRecognition===r)commandRecognition=null;
    // Restart one-shot recognition during TTS as well, keeping interruption available.
    if(awake&&(!receivedCommand||ttsSpeaking)){
      clearTimeout(commandRestartTimer);
      commandRestartTimer=setTimeout(startVoiceCommand,350);
    }
  };
  try{r.start()}catch(e){
    if(commandRecognition===r)commandRecognition=null;
    if(awake&&!ttsSpeaking)$("wakeHint").textContent="Could not start voice recognition. Click the orb to type, or press LISTEN to retry.";
  }
}
function beginWakeListening(){
  if(ttsSpeaking)return;
  const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
  if(!SR){$("wakeHint").textContent="This browser does not support wake-word listening. Click the orb to type.";setStatus("VOICE WAKE UNAVAILABLE");return}
  if(awake||wakeActive)return;
  wakeActive=true;wakeRecognition=new SR();wakeRecognition.lang="en-IN";wakeRecognition.continuous=true;wakeRecognition.interimResults=true;
  $("wakeOrb").classList.add("is-listening");
  $("wakeTitle").textContent="ULTRON IS STANDBY";
  $("wakeHint").textContent="Listening only for “ULTRON WAKE UP”. Click the orb to reveal typing.";
  setStatus("LISTENING FOR WAKE WORD");
  wakeRecognition.onresult=e=>{let heard="";for(let i=e.resultIndex;i<e.results.length;i++)if(e.results[i].isFinal)heard+=e.results[i][0].transcript+" ";if(/ultron[\s,.-]*(wake up|wake|awake)/i.test(heard))activateUltron()};
  wakeRecognition.onerror=e=>{wakeActive=false;$("wakeOrb").classList.remove("is-listening");if(e.error==="not-allowed"||e.error==="service-not-allowed"){$("wakeHint").textContent="Microphone permission is needed for wake-word detection. Allow it in Edge site settings.";setStatus("MICROPHONE PERMISSION NEEDED")}else if(!awake&&!ttsSpeaking){$("wakeHint").textContent="Wake-word listener paused by the browser. Click the orb to retry or type.";setStatus("WAKE LISTENER PAUSED")}};
  wakeRecognition.onend=()=>{wakeActive=false;$("wakeOrb").classList.remove("is-listening");if(!awake&&!ttsSpeaking){clearTimeout(restartWakeTimer);restartWakeTimer=setTimeout(beginWakeListening,900)}};
  try{wakeRecognition.start()}catch(_){wakeActive=false;$("wakeOrb").classList.remove("is-listening")}
}
$("wakeOrb").addEventListener("click",()=>{
  if(!manualConsoleOpen){showManualConsole();$("wakeHint").textContent=awake?"ULTRON awake. Type a command below.":"Typing console open. Wake-word monitoring remains active.";}
  else{$("composerWrap").hidden=true;$("quickActions").hidden=true;$("chatlog").hidden=true;manualConsoleOpen=false;$("wakeHint").textContent=awake?"ULTRON is awake and listening for voice commands.":"Listening only for “ULTRON WAKE UP”. Click the orb to type.";}
});
$("listen").onclick=()=>{if(!ttsSpeaking)startVoiceCommand()};
// Typed or spoken sleep command returns ULTRON to wake-word-only standby.
const originalSend=send;
send=async function(){const value=$("message").value.trim();if(/^(?:please\s+)?stop[\s,.-]*ultron[.! ]*$/i.test(value)||/^(?:please\s+)?ultron[\s,.-]*(?:stop|go to sleep|sleep|stand by|standby)[.! ]*$/i.test(value)){ $("message").value="";addMessage(value,"user");stopUltron();return;}return originalSend()};
(async()=>{if(token()){try{await api("/api/status");setStatus("LISTENING FOR WAKE WORD")}catch(e){setStatus("TOKEN REQUIRED")}}else{setStatus("TOKEN REQUIRED");$("settingsPanel").hidden=false}beginWakeListening()})();


// VoiceOS-style in-console dictation and selection-aware voice editing.
let dictationRecognition = null;
function startDictation(editSelection = false) {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) { addMessage("Voice dictation is unavailable in this browser. Use Microsoft Edge or Chrome."); return; }
  if (dictationRecognition) { try { dictationRecognition.stop(); } catch (_) {} dictationRecognition = null; }
  const input = $("message");
  const start = input.selectionStart ?? input.value.length;
  const end = input.selectionEnd ?? input.value.length;
  const selected = input.value.slice(start, end);
  if (editSelection && !selected.trim()) {
    addMessage("Select text in the ULTRON message box first, then choose VOICE EDIT.");
    input.focus();
    return;
  }
  const recognition = new SR();
  dictationRecognition = recognition;
  recognition.lang = "en-IN";
  recognition.continuous = false;
  recognition.interimResults = false;
  $("dictateBtn").textContent = "LISTENING…";
  recognition.onresult = async event => {
    const spoken = event.results?.[0]?.[0]?.transcript?.trim();
    if (!spoken) return;
    if (!editSelection) {
      input.setRangeText(spoken + " ", start, end, "end");
      input.focus();
      return;
    }
    $("voiceEditBtn").textContent = "EDITING…";
    try {
      const prompt = "Rewrite only the selected text below according to this spoken editing instruction. Return only the revised text, with no explanation.\n\nSelected text:\n" + selected + "\n\nInstruction:\n" + spoken;
      const result = await api("/api/chat", {method:"POST", body:JSON.stringify({message:prompt})});
      input.setRangeText(result.reply || selected, start, end, "select");
      input.focus();
      addMessage("Voice edit applied to the selected text. Review it before sending.");
    } catch (error) {
      addMessage("Voice edit failed: " + error.message);
    } finally {
      $("voiceEditBtn").textContent = "VOICE EDIT";
    }
  };
  recognition.onerror = event => addMessage("Dictation error: " + (event.error || "microphone unavailable"));
  recognition.onend = () => {
    if (dictationRecognition === recognition) dictationRecognition = null;
    $("dictateBtn").textContent = "DICTATE";
  };
  try { recognition.start(); } catch (error) { addMessage("Could not start dictation: " + error.message); }
}
$("dictateBtn").addEventListener("click", () => startDictation(false));
$("voiceEditBtn").addEventListener("click", () => startDictation(true));

// Periodic authenticated health check; only the explicitly safe workspace
// recovery is requested. Source-code changes and package installs are never automatic.
async function runSelfHealingCheck() {
  if (!token() || document.hidden) return;
  try {
    const report = await api("/api/health/self-healing?repair=true", {method:"GET"});
    if (report.repairs?.length) addMessage("ULTRON self-healing: " + report.repairs.join(" "));
    if (report.status !== "healthy") {
      const issues = Object.entries(report.checks || {}).filter(([, value]) => !value.ok).map(([key, value]) => key + ": " + value.detail);
      if (issues.length) setStatus("SYSTEM DEGRADED — CHECK REQUIRED");
    }
  } catch (_) { /* health polling must never interrupt normal use */ }
}
setTimeout(runSelfHealingCheck, 5000);
setInterval(runSelfHealingCheck, 60000);


// Instagram Creator Manager UI. All actions use the authenticated ULTRON API.
(function initInstagramManager(){
  const byId = id => document.getElementById(id);
  const panel = byId("instagramPanel");
  const quick = byId("instagramQuick");
  if (!panel || !quick) return;
  quick.addEventListener("click", () => { panel.hidden = !panel.hidden; });
  byId("instagramClose")?.addEventListener("click", () => { panel.hidden = true; });
  const status = byId("instagramStatusText");
  const publishStatus = byId("instagramPublishText");
  const setText = (node, value) => { if (node) node.textContent = value; };
  byId("instagramStatus")?.addEventListener("click", async () => {
    setText(status, "Checking saved Instagram credential…");
    try {
      const data = await api("/api/instagram/status");
      setText(status, data.connected
        ? "Credential configured (" + (data.credential_source || "encrypted database") + "). Account verification is still required."
        : "Instagram is not connected.");
    } catch (error) { setText(status, "Connection check failed: " + error.message); }
  });
  byId("instagramVerify")?.addEventListener("click", async () => {
    setText(status, "Verifying account with Meta…");
    try {
      const data = await api("/api/instagram/verify");
      setText(status, data.verified
        ? "Verified @" + data.username + " · account " + data.account_id + ". " + data.note
        : "Meta did not verify the account.");
    } catch (error) { setText(status, "Verification failed: " + error.message); }
  });
  byId("instagramInsights")?.addEventListener("click", async () => {
    setText(status, "Loading weekly Instagram insights…");
    try {
      const data = await api("/api/instagram/insights?period=week");
      setText(status, "Weekly insights: " + JSON.stringify(data));
    } catch (error) { setText(status, "Insights unavailable: " + error.message); }
  });
  byId("instagramPublish")?.addEventListener("click", async () => {
    const videoUrl = byId("instagramVideoUrl")?.value.trim();
    const caption = byId("instagramCaption")?.value || "";
    if (!videoUrl) { setText(publishStatus, "Enter a publicly accessible MP4 URL first."); return; }
    let parsed;
    try { parsed = new URL(videoUrl); } catch (_) { setText(publishStatus, "Enter a valid HTTPS video URL."); return; }
    if (parsed.protocol !== "https:") { setText(publishStatus, "Only HTTPS video URLs are accepted."); return; }
    const approved = window.confirm("Publish this Reel to Instagram now? This will make it public according to your account settings.");
    if (!approved) { setText(publishStatus, "Publishing cancelled. Nothing was posted."); return; }
    setText(publishStatus, "Sending Reel to Meta. Keep this page open while processing…");
    try {
      const data = await api("/api/instagram/publish/reel", {method:"POST", body:JSON.stringify({video_url:videoUrl, caption, share_to_feed:true, confirm:true})});
      setText(publishStatus, data.published
        ? "Instagram confirmed publication. Media ID: " + data.media_id
        : "Meta did not confirm publication.");
    } catch (error) { setText(publishStatus, "Publishing failed: " + error.message); }
  });
})();
