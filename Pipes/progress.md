# Progress Notes

## Current Pipeline Adjustments

- `AR_NO_OTIO_INSERT_PIPE_XML.py` now uses `independant_precise_renamer_with_extract.py` for the precise renamer step.
- Swisser HTML fetching happens automatically on Monday–Wednesday; other days reuse the latest export unless none exist.
- XML insert generation runs `program6.py` instead of `program5.py`.
- Post-clap comparison uses `post_clap_comparser_with_comment_subscribe_tippee_intro_Zoom.py`.

These changes have not been run end-to-end in this session, so consider executing the pipeline to validate the new behavior.

## Groq + HTML Mode

- Added `GROQ_WITH_HTML_PIPE.py`, a standalone runner that mirrors the Groq rush/transcription flow while staging Swisser HTML assets, syncing insert downloads, and auto-running `unified_insert_creator`/`program6_universal`.
- The pipeline now calls `Comparser/program/groq_html_comparser.py` to keep the HTML reference for alignment and to append hashtag/link/metric columns used by insert generators.
- Detected hashtags trigger the tweet cloud workflow automatically (`tweets_cloud.py` + `animate_tweet_cloud.py`) so the resulting animations land alongside the other inserts.
- The comparser emits city/country splits plus key-number columns, enabling the new midjourney/3D location assets under `swisser/Universal_pipe/asset/midjourney_animation/universal_fr`.
