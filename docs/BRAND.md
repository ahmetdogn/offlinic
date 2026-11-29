# Brand

Offlinic's mark is a circle sorted into four quadrants by a plus: the inbox split into compartments, closed on every side because nothing leaves the practice. The apricot top-right quadrant means "this one first".

## Files

| Path | What |
| --- | --- |
| `app/ui/offlinic.css` | All colour tokens for three themes + the `ofl-` component classes. Generated; do not edit by hand. |
| `app/ui/theme.js` | Theme switch: `offlinicTheme.set("light" \| "dark" \| "contrast" \| "auto")` |
| `app/ui/assets/logo/` | Lockup, mark, favicon, app icon (SVG) |
| `app/ui/assets/icons/` | 10 line icons (24px grid, `currentColor`) used instead of emoji. The UI draws the same set inline from `ICONS` in `app/ui/app.js`, plus `clip` (paperclip, attachments), which exists only there |
| `app/ui/brand-demo.html` | Every component in all three themes (reference markup, not part of the app) |
| `assets/brand/` | `offlinic.icns` for the macOS bundle, app icon PNGs, social preview 1280x640 |

## Themes

`light` (Sprechstunde, default), `dark` (Nachtdienst), `contrast` (Kontrast, every text pair 7:1, WCAG AAA). Without `data-theme` the UI follows macOS dark mode and "increase contrast". Every text/background pair is checked: 4.5:1 or more in light and dark.

## Rules

- Red is reserved for Notfall (chip, "Rückruf sofort" banner, row tint).
- Priority is shown by word, shape and colour: Notfall solid with "!", hoch dot, mittel ring, niedrig plain.
- Apricot is the logo's spark only, never a UI state.
- System fonts only (SF Pro / SF Pro Rounded): no font files, no CDN, works offline.
- Attachments are neutral, never a state: the 📎 chip in a row is `clip` + count in the row's own
  colour (outline, 80 % opacity), and the PDF text in the detail view is a collapsed block on
  `--surface-2` with a `--text-muted` summary line ("Text (2 Seiten) · DE · übersetzt → EN · gekürzt").
  A PDF never tints a row; only the priority does.
- Machine translation is always labelled, for the mail and for PDF texts alike: "Maschinelle
  Übersetzung, nur zur Orientierung" under the text, "übersetzt → XX" on each PDF block. The
  original is one click away ("Original" / "Englisch"), never hidden.
- Words, not jargon, for what Offlinic could not read: "kein lesbarer Text (Scan?) – Original öffnen",
  not "OCR fehlt" or an error colour.

Full brand book: Offlinic Design System (shared on request).
