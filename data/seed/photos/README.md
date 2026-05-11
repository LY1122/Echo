# Seed photos

For the 1-day MVP we leave this directory empty. Diaries with `photo` paths
will gracefully fall back to text-only ingestion when the file does not exist
(see `tools/vision.py` `describe_image_or_skip`).

## Generating real photos (optional, for demo polish)

Run `python -m echo.scripts.generate_avatars` after setting `GOOGLE_API_KEY`.
The script uses Gemini Imagen with the seed prompt described in the project
plan to produce 6 Maggie scene avatars and the 9 referenced diary photos.

For the GitHub-submission + recorded demo path, screenshots in `docs/demo/`
are sufficient.
