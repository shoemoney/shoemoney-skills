# Building a photoreal book cover from an identity LoRA render (lessons)

- **Render the subject and the prop as ONE scene.** Three attempts at compositing a separate
  portrait and a separate glowing-envelope render failed (screen-blend put the prop over the face,
  a luminance alpha let the blue background bleed through dark clothing, a flood-fill matte broke
  because crushing the backdrop also crushed the shirt's shadows into the background component).
  One prompt — "holding a glowing golden envelope at chest height, lightning striking it, pure black
  background" — produced a usable scene first try.
- **Cut with rembg, keep the glow with a mask union.** `rembg.remove()` drops thin lightning and
  sparks; union its alpha with `warm & (lum > 120)` where warm = R > 1.2·B. Paste normally over the
  gradient; do not screen-blend a subject.
- **An identity LoRA leaks.** With `lora_scale 0` the prompt for a lone envelope still rendered the
  subject behind it — the wrapper prepends the trigger caption. For props, mask by colour or use a
  model without the LoRA.
- Typography: draw shadow and fill with the SAME per-character spacing loop, or the shadow becomes a
  misaligned ghost. Gold gradient type = text mask × vertical gradient (255,236,150 → 212,160,40 →
  255,224,120). Helvetica Neue Condensed Black (face index lookup by name in the .ttc) reads like the
  banner's display face; Futura Bold for the brand mark; EB Garamond for back-cover body.
- Back cover layout must wrap the bio around the barcode zone (bottom-right 2×1.2 in + 0.25 in
  margins); wrap width switches to `barcode_left - x` once y passes the barcode top.
- Kindle cover from the same design: render at 1600×2560; print front: render the design scaled into
  the trim box and let the bleed be gradient (paperback) or the board face only (hardcover, so the
  brand line stays ≥0.25 in from the board edge).
