+++
title = "Migrating from Notion to Obsidian"
author = ["Diego Zamboni"]
summary = "A few notes on moving my digital filing cabinet from Notion to Obsidian, and the plugins I have settled on for now."
date = 2026-12-07T11:40:00+01:00
tags = ["pkm", "obsidian", "notion"]
draft = false
creator = "Emacs (Org mode + ox-hugo)"
featureimage = "img/generated/2026-12-02-migrating-from-notion-to-obsidian.webp"
+++

I recently moved my digital filing cabinet from [Notion](https://www.notion.so/) to [Obsidian](https://obsidian.md/). This was triggered by recent changes in Notion's pricing and limits, but Obsidian had been on my radar for a long time. Its main attraction for me is having my notes and documents as local files in open formats, while still being able to access them from my computer and my phone.

The migration itself was surprisingly uneventful. The official [Importer](https://obsidian.md/help/plugins/importer) plugin did a very good job, including importing my Notion databases. I also took the opportunity to bring back my old Evernote notes (in a separate vault for now, I'll decide what to do with them later). I now use Obsidian's built-in [Bases](https://obsidian.md/help/bases) for my database-like views, using folders to determine which notes belong in each one.

These are the community plugins I have settled on so far:

-   [Remotely Save](https://github.com/remotely-save/remotely-save) for synchronization. I experimented with Self-hosted LiveSync and looked into Git-based synchronization, but Remotely Save worked right out of the box so it stayed.
-   [AutoDater](https://community.obsidian.md/plugins/autodater) to maintain `Created` and `Updated` properties automatically on both desktop and iOS. I prefer keeping these dates in the notes themselves rather than relying on filesystem timestamps.
-   [Notebook Navigator](https://notebooknavigator.com/) for browsing my notes. It provides a very nice Notion/Evernote-like experience, with a list of notes with thumbnails, but also many other features, including using the `Created` and `Updated` timestamps natively. The author has a [very detailed video](https://www.youtube.com/watch?v=m2maDNtho7Y) describing its features, which I have found very useful.
-   [Tasks](https://community.obsidian.md/plugins/obsidian-tasks-plugin) for task management. I use it for recurring tasks (e.g. payments, etc.) and a dashboard that brings together the tasks that need my attention.
-   [Image Manager](https://community.obsidian.md/plugins/image-manager) for finding stock images, downloading them into my vault, and using them as note banners or inline images. I like that the images are stored locally along with everything else.

I also built a small [iOS Share Sheet integration with Scriptable]({{< relref "2026-12-01-obsidian-ios-share-sheet-scriptable" >}}) to make filing documents from my phone as convenient as possible. My document-scanning shortcut now feeds into the same workflow.

For backups, I added my Obsidian directory to my existing [rclone](https://rclone.org/) setup, which stores encrypted copies in Backblaze B2 independently of synchronization.

So far I'm quite happy with the move. Between Notebook Navigator and some manual tweaking, the user experience is actually very similar to Notion or Evernote. One of the things I like most about Obsidian is that I can gradually build the environment I want without changing the underlying format of my notes.

A couple of demonstrative screenshots for my "Cars" database in Notion and in Obsidian, showing how the UI can be pretty much the same.

{{< figure src="cars-notion.png" caption="<span class=\"figure-number\">Figure 1: </span>Car database view in Notion" >}}

{{< figure src="cars-obsidian.png" caption="<span class=\"figure-number\">Figure 2: </span>Car database view in Obsidian" >}}
