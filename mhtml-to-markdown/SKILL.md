---
name: mhtml-to-markdown
description: Convert Weibo articles saved as .mhtml or .mht to Markdown with local images. Use when converting a saved Weibo article and preserving its structure, headings, and captions.
---

# MHTML to Markdown

## Output

Create:
- one `.md` file
- one sibling `.assets` directory for extracted images
- one `.article.html` file used as input to Pandoc

Preserve when possible:
- title and source metadata
- author, time, and location metadata
- heading hierarchy
- paragraph spacing
- figures and captions

## Workflow

1. Run `scripts/convert_mhtml_to_md.py` with the source file path.
2. By default, write output next to the source file unless the user asks for another location.
3. Review the generated Markdown and remove leftover site chrome or style-only markup if needed.
4. Tell the user where the `.md` file and `.assets` directory were written.

## Command

```bash
python3 /absolute/path/to/mhtml-to-markdown/scripts/convert_mhtml_to_md.py /absolute/path/to/file.mhtml
```

Pass `--output-dir /absolute/path/to/output` to write the files elsewhere.

## Notes

- The script extracts the embedded HTML from the MHTML payload and avoids comments, recommendations, and other page chrome when it can isolate a main content area.
- It localizes article images into a sibling assets directory and rewrites image links to relative paths.
- It uses `pandoc`, so if conversion quality is poor or `pandoc` is missing, explain that clearly and stop.
