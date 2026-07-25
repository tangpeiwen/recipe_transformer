# recipe_transformer

## OpenAI video transcription

Video transcription uses OpenAI by default. Set:

```bash
OPENAI_API_KEY_AUDIO=...
TRANSCRIPTION_PROVIDER=openai
OPENAI_TRANSCRIPTION_BASE_URL=https://api.tu-zi.com/v1
OPENAI_TRANSCRIPTION_MODEL=gpt-4o-mini-transcribe
```

When a Xiaohongshu video URL is saved, the backend uploads the video to Cloudinary, downloads that Cloudinary URL, sends the file to OpenAI transcription, and adds the transcript to the recipe analysis input.

If transcription fails or is disabled with `TRANSCRIPTION_PROVIDER=off`, the video is still saved with the existing title, description, images, and video link.
