+++
title = "Migrating from Notion to Obsidian"
author = ["Diego Zamboni"]
summary = "A few notes on moving my digital filing cabinet from Notion to Obsidian, and the plugins I have settled on for now."
date = 2026-12-02T00:00:00+01:00
tags = ["pkm", "obsidian", "notion"]
draft = true
creator = "Emacs (Org mode + ox-hugo)"
+++

I recently moved my digital filing cabinet from [Notion](https://www.notion.so/) to [Obsidian](https://obsidian.md/). The main attraction for me is having my notes and documents as local files in open formats, while still being able to access them from my computer and my phone.

The migration itself was surprisingly uneventful. The official [Importer](https://obsidian.md/help/plugins/importer) plugin did a very good job, including importing my Notion databases. I also took the opportunity to bring back my old Evernote notes.

I have settled on the following plugins for now:

- [Remotely Save](https://github.com/remotely-save/remotely-save) for synchronization. I experimented with Self-hosted LiveSync and looked into Git-based synchronization, but Remotely Save has been working well for me, so I see no reason to change it.
- [AutoDater](https://community.obsidian.md/plugins/autodater) to maintain `Created` and `Updated` properties automatically. I prefer keeping these dates in the notes themselves rather than relying on filesystem timestamps, which don't always survive synchronization.
- [Notebook Navigator](https://notebooknavigator.com/) for browsing my notes. Apart from its nice interface, it allows me to sort notes by my custom date properties, which is particularly useful for my document archive.

I also built a small [iOS Share Sheet integration]({{< relref "2026-12-01-obsidian-ios-share-sheet-scriptable" >}}) to make filing documents from my phone as convenient as possible.

So far I'm quite happy with the move. There are many more plugins to explore, but for now I'd rather spend some time actually using Obsidian.
