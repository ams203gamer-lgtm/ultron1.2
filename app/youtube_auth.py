from .youtube import get_youtube_service

if __name__ == "__main__":
    service = get_youtube_service()
    result = service.channels().list(part="snippet", mine=True).execute()
    channels = result.get("items", [])
    if channels:
        print("Connected channel:", channels[0]["snippet"]["title"])
    else:
        print("OAuth succeeded, but no channel was returned.")
