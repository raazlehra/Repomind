# Social Preview Guidance

Use the public website metadata as the source of truth for title and description.

Recommended preview image:

- Size: 1200 x 630 PNG.
- Content: **Lehraz Atlas Free** wordmark, "Open-source, local-first repository intelligence, code context, dependency analysis and test-impact planning for developers and AI coding agents", and "Index once. Understand everywhere."
- Visual style: developer-tool aesthetic, high contrast, no fake usage counts, no testimonials, no customer logos, and no unsupported savings claims.
- GitHub Pages path after adding the image: `assets/social-preview.png` (or `docs/assets/social-preview.png` if hosted from `docs/`).

After the image exists, add (updating the repository path once `Repomind` is renamed to `lehraz-atlas` or `repomind-site` is moved):

```html
<meta property="og:image" content="https://raazlehra.github.io/repomind-site/assets/social-preview.png" />
<meta name="twitter:image" content="https://raazlehra.github.io/repomind-site/assets/social-preview.png" />
```
