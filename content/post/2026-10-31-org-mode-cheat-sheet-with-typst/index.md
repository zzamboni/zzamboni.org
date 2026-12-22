+++
title = "A personal Emacs cheat sheet with Org and Typst"
author = ["Diego Zamboni"]
summary = "Why and how to maintain a personal Emacs cheat sheet with Org-mode"
date = 2026-12-21T22:51:00+01:00
publishDate = 2027-01-05T15:00:00+01:00
tags = ["emacs", "orgmode", "typst", "documentation", "howto"]
draft = false
creator = "Emacs (Org mode + ox-hugo)"
featureimage = "img/generated/2026-10-31-org-mode-cheat-sheet-with-typst.webp"
+++

I have used Emacs for a long time, and my configuration has grown complex enough to accumulate plenty of useful commands that I promptly forget when I need them. For this reason I decided to create a [personal cheat sheet](https://github.com/zzamboni/dot-doom/blob/main/cheatsheet.pdf): short tables of tasks, keybindings, and command names I use in blogging, inserting images, and working with Org documents. My goal was not to document every possible Emacs command, but to focus on those I use infrequently enough to forget, but frequently enough to be necessary.

The source [cheatsheet.org](https://github.com/zzamboni/dot-doom/blob/main/cheatsheet.org) is of course written in Org mode. I also want a readable PDF that I can keep while I work. The first version used Org's LaTeX exporter; I recently switched it to [Typst](https://typst.app/) using [ox-typst](https://github.com/jmpunkt/ox-typst).


## Keeping the source readable {#keeping-the-source-readable}

Most of the file is still headings, short explanations, and three-column Org tables. For example:

```org
| Action                | Shortcut | Command                  |
|-----------------------+----------+--------------------------|
| Narrow to one subtree | C-x n s  | org-narrow-to-subtree     |
| Restore entire buffer | C-x n w  | widen                    |
```

I include command names because some shortcuts are specific to [my configuration]({{< relref "my-doom-emacs-configuration-with-commentary" >}}). The PDF should help me remember what a binding does, and the Org source should remain useful when read directly on GitHub.

The presentation settings live at the top of the same file, so I can change the layout without rewriting the reference material.


## Exporting through ox-typst {#exporting-through-ox-typst}

In my literate Doom configuration I install and load the exporter:

```emacs-lisp
;; Package declaration, tangled to packages.el:
(package! ox-typst)

;; Configuration, tangled to config.el:
(use-package! ox-typst
  :after org)
```

Of course, [Typst](https://typst.app/) also needs to be installed and available to Emacs. I can then run the standard `M-x org-typst-export-to-pdf`. The exporter also registers a `y` prefix in Org's export dispatcher.

The pipeline is straightforward: Org source becomes Typst source, which Typst compiles to PDF. I keep the Org source and the resulting [PDF](https://github.com/zzamboni/dot-doom/blob/main/cheatsheet.pdf) in the repository.


## Encapsulating layout in the header {#encapsulating-layout-in-the-header}

I chose the [cram-snap](https://typst.app/universe/package/cram-snap/) package as the starting point for the layout, pinned to version `0.2.2`. My header sets A4 paper, margins, fonts, colors, and spacing. Here is an early example of the arrangement (you can see the full version in [cheatsheet.org](https://github.com/zzamboni/dot-doom/blob/main/cheatsheet.org)):

```org
#+options: toc:nil num:nil author:nil date:nil
#+typst_header: #import "@preview/cram-snap:0.2.2": cram-snap
#+typst_header: #set page(paper: "a4", margin: 14mm)
#+typst_header: #set text(font: "Source Sans 3", size: 10pt)
#+typst_header: #show: doc => context cram-snap(title: document.title, column-number: 1, doc)
#+typst_header: #show raw: set text(font: "Cascadia Code", size: 8.2pt)
```

Using `#+typst_header:` to configure the layout means that the Org document can still be exported in other formats without losing any information.

{{< tip >}}
I maintain most of the Typst headers with the help of Codex, which is very good at translating the description of what I want into Typst configuration and code.
{{< /tip >}}


## Tables needed one extra step {#tables-needed-one-extra-step}

The main layout issue was the tables. By default, `ox-typst` gave the three columns equal widths and represented the heading row as ordinary cells. That wastes space on short keybindings and leaves too little room for the descriptions.

I added a Typst show rule that rebuilds those tables with widths of `23%`, `20%`, and `57%`, and wraps the first three cells in `table.header(repeat: true, ...)`. Expanded for readability, the rule looks like this:

```typst
#show table: it => if it.children.first().func() == table.header {
  it
} else {
  table(
    columns: (23%, 20%, 57%),
    inset: (x: 5pt, y: 3pt),
    table.header(repeat: true, ..it.children.slice(0, 3)),
    ..it.children.slice(3),
  )
}
```

In the Org file this is another `#+typst_header:` line. It is tailored to my uniform three-column tables; it would need adjusting before applying it to a document with different table shapes.


## A live reference I can keep updating {#a-live-reference-i-can-keep-updating}

Adding a new command usually means adding a row to an Org table and exporting again. I do this whenever I figure out or remember a new command that I think I'll need again in the future.

The [complete source](https://github.com/zzamboni/dot-doom/blob/main/cheatsheet.org) includes the details omitted here. For this small document, Org handles the writing and Typst handles the page layout, which is exactly the division of work I wanted.

{{< note >}}
The idea is to create a personal cheat sheet based on your own use. Feel free to use mine as a starting point, but customize it to make it yours!
{{< /note >}}
