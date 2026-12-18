#let heidelberg-red = rgb("#c61826")
#let oxblood = rgb("#590d08")
#let sand = rgb("#faf8f4")
#let sand-border = rgb("#e3ddd2")

#let serif-font = ("New Computer Modern", "Songti SC", "Noto Serif CJK SC", "Kohinoor Devanagari", "Noto Serif Devanagari")
#let sans-font = ("Helvetica Neue", "Noto Sans", "PingFang SC", "Noto Sans CJK SC")

// Uniform Chicago-style bibliography entry used across all introductions
#let bib-entry(body) = block(
  above: 0.35em,
  below: 0.95em,
  inset: (left: 1.8em),
  width: 100%,
)[
  #set text(size: 10pt, fill: luma(25))
  #set par(first-line-indent: 0pt, justify: false, leading: 0.74em)
  #h(-1.8em)#body
]

#let chinacomx-article(
  title: "",
  short-title: "",
  intro-author: "",
  translator: "",
  running-author: "",
  pub-date: "",
  url: "",
  qr-path: none,
  cover-path: none,
  body,
) = {
  let cite-author = if intro-author != "" { intro-author } else { translator }

  set document(
    title: title,
    author: if cite-author != "" { cite-author } else { "ChinaComx Project" },
  )

  set page(
    paper: "a4",
    margin: (top: 25mm, bottom: 24mm, left: 31mm, right: 31mm),
    header: context {
      let pg = counter(page).get().first()
      if pg > 1 {
        set text(size: 8pt, fill: luma(85), font: sans-font)
        if calc.even(pg) {
          grid(
            columns: (auto, 1fr),
            align: (left, right),
            [#pg],
            text(weight: "medium", tracking: 0.06em, fill: oxblood)[CHINACOMX · CHINESE COMICS IN TRANSLATION],
          )
        } else {
          let running = if running-author != "" {
            running-author + " · " + short-title
          } else {
            short-title
          }
          grid(
            columns: (1fr, auto),
            align: (left, right),
            [#running],
            [#pg],
          )
        }
        v(-3pt)
        line(length: 100%, stroke: 0.4pt + sand-border)
      }
    },
    footer: context {
      let pg = counter(page).get().first()
      if pg == 1 {
        set text(size: 7.5pt, fill: luma(110), font: sans-font)
        line(length: 100%, stroke: 0.4pt + sand-border)
        v(3pt)
        grid(
          columns: (1fr, auto),
          link(url)[#url],
          [1],
        )
      }
    },
  )

  set text(
    font: serif-font,
    size: 10.5pt,
    fill: luma(25),
    lang: "en",
  )

  set par(
    justify: true,
    leading: 0.78em,
    spacing: 1.45em,
    first-line-indent: 1.5em,
  )

  set list(
    spacing: 1.05em,
    indent: 0.8em,
    body-indent: 0.6em,
    marker: text(fill: heidelberg-red)[•],
  )

  set enum(
    spacing: 1.05em,
    indent: 0.8em,
    body-indent: 0.6em,
  )

  set quote(block: true)
  show quote.where(block: true): it => block(
    inset: (x: 18pt, y: 2pt),
  )[
    #set text(size: 9.8pt, fill: luma(30))
    #set par(first-line-indent: 0pt, leading: 0.72em, spacing: 0.9em)
    #it.body
  ]

  // Hanging-indent footnotes (number flush left, text indented after number)
  set footnote.entry(
    indent: 0pt,
    separator: line(length: 30%, stroke: 0.5pt + oxblood),
    clearance: 11pt,
    gap: 6pt,
  )
  show footnote.entry: it => {
    let loc = it.note.location()
    let num = numbering(it.note.numbering, ..counter(footnote).at(loc))
    set text(size: 8.5pt, fill: luma(45))
    set par(leading: 0.62em, spacing: 0.45em, justify: true, first-line-indent: 0pt)
    grid(
      columns: (1.2em, 1fr),
      align: (left + top, left + top),
      [#super(num)],
      it.note.body,
    )
  }

  show link: it => {
    set text(fill: oxblood)
    it
  }

  // Heading hierarchy (levels 2–5), sticky to prevent orphaned headings
  show heading.where(level: 2): it => block(sticky: true, above: 2.1em, below: 0.9em)[
    #set par(first-line-indent: 0pt, justify: false)
    #text(size: 12.5pt, weight: "bold", fill: luma(15), it.body)
  ]

  show heading.where(level: 3): it => block(sticky: true, above: 1.6em, below: 0.7em)[
    #set par(first-line-indent: 0pt, justify: false)
    #text(size: 11pt, weight: "semibold", style: "italic", fill: luma(35), it.body)
  ]

  show heading.where(level: 4): it => block(sticky: true, above: 1.3em, below: 0.5em)[
    #set par(first-line-indent: 0pt, justify: false)
    #text(size: 10.5pt, weight: "semibold", fill: luma(20), it.body)
  ]

  show heading.where(level: 5): it => block(sticky: true, above: 1.1em, below: 0.4em)[
    #set par(first-line-indent: 0pt, justify: false)
    #text(size: 10pt, weight: "semibold", style: "italic", fill: luma(50), it.body)
  ]

  // ---- Page 1 Academic Masthead ----
  {
    set text(font: sans-font)
    set par(first-line-indent: 0pt, justify: false)
    grid(
      columns: (1fr, auto),
      align: (left, right),
      text(size: 9pt, weight: "bold", tracking: 0.08em, fill: oxblood)[CHINACOMX · CHINESE COMICS IN TRANSLATION],
      text(size: 8.5pt, fill: luma(85))[#if pub-date != "" { pub-date } else { "Heidelberg University" }],
    )
    v(2.5pt)
    text(size: 7.5pt, fill: luma(100))[Heidelberg University · Centre for Asian and Transcultural Studies · ERC Grant Agreement No. 101088049]
    v(6pt)
    line(length: 100%, stroke: 1.5pt + heidelberg-red)
    v(-6.5pt)
    line(length: 100%, stroke: 0.4pt + oxblood)
  }

  v(14pt)

  // ---- Title Block + Optional Cover Thumbnail ----
  let title-col = [
    #set par(leading: 0.55em, justify: false, first-line-indent: 0pt, spacing: 0.45em)
    #text(size: 16.5pt, weight: "bold", fill: luma(12), hyphenate: false)[#title]
    #if intro-author != "" and translator != "" and intro-author != translator {
      v(6pt)
      text(size: 10.5pt, style: "italic", fill: luma(45))[Introduction: #intro-author]
      linebreak()
      text(size: 10.5pt, style: "italic", fill: luma(45))[Translation: #translator]
    } else if cite-author != "" {
      v(6pt)
      text(size: 10.5pt, style: "italic", fill: luma(45))[Introduction & Translation: #cite-author]
    }
    #v(10pt)
    #line(length: 32%, stroke: 0.9pt + heidelberg-red)
  ]

  if cover-path != none {
    grid(
      columns: (1fr, 34mm),
      column-gutter: 14pt,
      align: (left + top, right + top),
      title-col,
      box(stroke: 0.5pt + sand-border, inset: 2pt, fill: white)[
        #image(cover-path, width: 32mm, height: 42mm, fit: "contain")
      ],
    )
  } else {
    align(left)[#title-col]
  }

  v(14pt)

  // ---- Article Body ----
  body

  // ---- Closing Colophon Box ----
  v(20pt)
  block(
    breakable: false,
    width: 100%,
    inset: (x: 13pt, y: 12pt),
    stroke: (top: 1.5pt + heidelberg-red, bottom: 0.6pt + oxblood, left: 0.5pt + sand-border, right: 0.5pt + sand-border),
    fill: sand,
  )[
    #set text(font: sans-font, fill: luma(35))
    #set par(justify: false, leading: 0.6em, spacing: 0.65em, first-line-indent: 0pt)

    #grid(
      columns: if qr-path != none { (1fr, 20mm) } else { (1fr,) },
      column-gutter: 12pt,
      align: (left + horizon, right + horizon),
      [
        #text(size: 7.5pt, weight: "bold", tracking: 0.07em, fill: oxblood)[READ THE FULL LIANHUANHUA AND TRANSLATION ONLINE]
        #v(4pt)
        #text(size: 8.2pt, font: ("Menlo", "Courier New"))[#link(url)[#url]]
      ],
      ..if qr-path != none {
        (image(qr-path, width: 19mm, height: 19mm),)
      } else { () },
    )

    #v(7pt)
    #line(length: 100%, stroke: 0.4pt + sand-border)
    #v(6pt)

    #text(size: 7.5pt, weight: "bold", tracking: 0.07em, fill: oxblood)[HOW TO CITE]
    #v(2pt)
    #text(size: 8pt)[
      #if cite-author != "" {
        [#cite-author. "#title: Introductory Note." In _ChinaComx: Chinese Comics in Translation_, Heidelberg University#if pub-date != "" [, #pub-date]. #link(url)[#url].]
      } else {
        [_ChinaComx: Chinese Comics in Translation_. "#title." Heidelberg University#if pub-date != "" [, #pub-date]. #link(url)[#url].]
      }
    ]

    #v(6pt)
    #text(size: 7.5pt, weight: "bold", tracking: 0.07em, fill: oxblood)[LICENSING]
    #v(2pt)
    #text(size: 7.2pt, fill: luma(75))[
      Translations and transcriptions are licensed under *CC BY-NC-SA 4.0* for non-commercial educational, classroom, and research purposes with proper attribution; reproduction in formal academic publications or for commercial use requires prior written permission. Original Chinese texts and _lianhuanhua_ illustrations remain the intellectual property of their creators and publishers and are provided under educational fair use from the CATS-Seifert Collection at the Centre for Asian and Transcultural Studies (CATS), Heidelberg University. For copyright or attribution inquiries, please contact us via the project website.
    ]

    #v(6pt)
    #line(length: 100%, stroke: 0.4pt + sand-border)
    #v(4pt)
    #text(size: 7pt, fill: luma(95))[PDF created on: #datetime.today().display("[year]-[month]-[day]")]
  ]
}
