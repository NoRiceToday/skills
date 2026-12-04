# Picture blocks

The CSS of every block lives in `base.css`.

## Rules for every picture

- One idea per picture. If the picture needs a paragraph to explain it, redraw the picture.
- Labels use the reader's words. Names the reader will look up in the code (files, classes, variables, jobs) appear in code font, everything else in plain words.
- Colour carries meaning, the same on every page: grey = before, unchanged or outside the subject, blue = after or the subject, red = risk or the part that breaks, green = the recommended option.
- Everything is inline in the one file: no external CSS, fonts, images, scripts or Mermaid. A drawing beyond these blocks is inline SVG with `viewBox` and colours from the CSS variables.

## Choosing a block

| The question behind the confusion | Block |
|---|---|
| What changes, before versus after? What runs in which order? What runs in which case? | flow lanes, one row per state or case |
| How do the parts fit together, who calls whom? | layers, or inline SVG for anything that is not a stack |
| Which way should we go? | compare |
| How does it work, step by step? | steps |
| Which files or terms matter? | table |
| What must not be missed? | callout |

## flow lanes

One row per state, path or case; `before` greys a row, `.box.old` greys one box, `.box.risk` marks the breaking part.

```html
<div class="flow">
  <div class="lbl">vorher</div>
  <div class="lane before"><span class="box">A</span><span class="arrow">→</span><span class="box">B</span></div>
  <div class="lbl">nachher</div>
  <div class="lane"><span class="box wide">A und B in einem Schritt</span><span class="arrow">→</span><span class="box">C</span><span class="dur">12 min</span></div>
  <div class="sep"></div>
  <div class="lbl">Fehlerfall</div>
  <div class="lane"><span class="box">A</span><span class="arrow">→</span><span class="box risk">B scheitert</span></div>
</div>
```

## layers

Top calls bottom. `.hl` marks the layer the explanation is about.

```html
<div class="layers">
  <div class="layer"><h4>Browser</h4><div class="lane"><span class="box old">Seite</span></div></div>
  <div class="down">↓ HTTP</div>
  <div class="layer hl"><h4>backend · portal</h4><div class="lane"><span class="box">Controller</span><span class="arrow">→</span><span class="box">Service</span></div></div>
  <div class="down">↓ SQL</div>
  <div class="layer"><h4>Postgres</h4><div class="lane"><span class="box old">Tabelle sections</span></div></div>
</div>
```

## compare

One `.option` per way; the recommended one gets `.pick` and the tag. Pros and cons as `.pro` / `.con` list items.

```html
<div class="compare">
  <div class="option pick"><h4>Weg A<span class="tag">Empfehlung</span></h4>
    <p>Was dabei passiert, in einem Satz.</p>
    <ul><li class="pro">Vorteil</li><li class="con">Nachteil</li></ul></div>
  <div class="option"><h4>Weg B</h4>
    <p>Was dabei passiert, in einem Satz.</p>
    <ul><li class="pro">Vorteil</li><li class="con">Nachteil</li></ul></div>
</div>
```

## steps

```html
<ol class="steps">
  <li><h4>Was im ersten Schritt passiert</h4><p>Ein bis zwei Sätze, optional ein kleiner Block darunter.</p></li>
  <li><h4>Was danach passiert</h4><p>…</p></li>
</ol>
```

## table

```html
<table class="map">
  <tr><th>Datei</th><th>Rolle</th></tr>
  <tr><td><code>SectionService.java</code></td><td>lädt den Teilbaum</td></tr>
</table>
```

## callout

`.warn` for a trap, plain for the one sentence to remember.

```html
<div class="callout warn"><strong>Falle:</strong> ein Satz.</div>
```
