+++
title = "Building an iOS Share Sheet integration for Obsidian with Scriptable"
author = ["Diego Zamboni"]
summary = "How I built a Share Sheet action to archive documents, images, links and text directly into my Obsidian vault, using Scriptable for the implementation and two small iOS shortcuts for the integration."
date = 2026-12-01T00:00:00+01:00
tags = ["pkm", "obsidian", "ios", "scriptable", "shortcuts", "automation", "howto"]
draft = true
creator = "Emacs (Org mode + ox-hugo)"
featureimage = "img/generated/2026-12-01-obsidian-ios-share-sheet-scriptable.webp"
+++

As part of moving my digital filing cabinet to [Obsidian](https://obsidian.md/), I wanted to preserve one of the most important aspects of my previous setup: being able to file something away from my phone with as little friction as possible. A PDF invoice, a screenshot, a webpage or a piece of text should all be equally easy to archive.

I now have a single action called _File In Obsidian_ in the iOS Share Sheet. I select it, edit the suggested title if necessary, and the document is filed in my vault. A notification confirms that the operation succeeded, and tapping it opens the newly created note in Obsidian. My existing vault synchronization takes care of getting it to my other devices.

Getting there required a surprising amount of plumbing, but the resulting setup is quite simple to use and, more importantly, to maintain.


## Why Scriptable? {#why-scriptable}

I could implement much of this in [Shortcuts](https://support.apple.com/guide/shortcuts/welcome/ios), but as the logic grew, I wanted something I could edit on my computer, keep under version control and update without rearranging a collection of graphical actions on my phone.

[Scriptable](https://scriptable.app/) lets me write JavaScript on iOS and provides APIs for working with files, presenting dialogs, receiving shared content and scheduling notifications. I already use it for some home-screen widgets, so I added the archiving script to my [Scriptable repository](https://github.com/zzamboni/scriptable-widgets).

The division of responsibilities is straightforward: Shortcuts handles the iOS integration, Scriptable handles the archiving logic, and Obsidian handles the resulting notes. There is no server or Obsidian plugin required for the capture itself.


## What the script does {#what-the-script-does}

The complete implementation is in [Archive to Obsidian.js](https://github.com/zzamboni/scriptable-widgets/blob/main/scripts/Archive%20to%20Obsidian.js). It accepts files, images, URLs and plain text, suggests a title based on the input, and prompts me to confirm or edit it.

I keep the following configuration at the top of the script:

```javascript
const CONFIG = {
  bookmark: "ObsidianVault",
  notesFolder: "Document Archive",
  attachmentsFolder: "Attachments",
  embedAttachments: true,
  notifyOnSuccess: true,
  openNoteShortcut: "Open Obsidian Note",
  notificationDelay: 0,
  debug: false,
};
```

The bookmark gives Scriptable access to the root of my vault. The script creates a Markdown note in `Document Archive`, saves any attachments in `Attachments`, and inserts relative Markdown links (or embeds for supported media). It preserves the original format of shared files and avoids saving an image twice when iOS supplies both an image and a file representation.

For example, a PDF might produce the following note, named `2026-12-01 Electricity bill.md`:

```markdown
---
Created: 2026-12-01T17:00:00
Updated: 2026-12-01T17:00:00
---

![2026-12-01 Electricity bill - invoice.pdf](../Attachments/2026-12-01%20Electricity%20bill%20-%20invoice.pdf)
```

The timestamps are explicit note properties rather than filesystem timestamps. This is useful for my archive because I can sort notes by their creation or update date without depending on modification times surviving synchronization.

The script also handles filename collisions, attempts to remove copied attachments if archiving fails, and has an optional debug mode. None of this logic needs to be duplicated in Shortcuts.


## Connecting it to the Share Sheet {#connecting-it-to-the-share-sheet}

Scriptable has a native Share Sheet action, but it requires me to select _Run Script_ and then choose the script. I wanted a dedicated action instead.

My _File In Obsidian_ shortcut accepts shared content and dispatches it to the same Scriptable script. One complication is that Scriptable's _Run Script_ action expects a particular input type. I tried setting the type dynamically from the shortcut input, but that did not work. The solution was to use a small dispatcher:

-   Get Type of Shortcut Input.
-   For URLs or Safari webpages, extract the URLs and run the script with input type _URLs_.
-   For text, run the script with input type _Text_.
-   Otherwise, run the script with input type _Files or Images_.

Each branch calls the same `Archive to Obsidian` script, with the appropriate typed input. I enable _Open When Run_ for the Scriptable actions, since the current implementation uses an interactive title dialog and a file bookmark created in the Scriptable app. Running everything invisibly in the background would be nice, but for now I prefer the reliable implementation.


## Opening the archived note {#opening-the-archived-note}

Scriptable's [Notification API](https://docs.scriptable.app/notification/) has an `openURL` property, and [Obsidian has a URI scheme](https://help.obsidian.md/uri) for opening a particular note. It seemed natural to combine them:

```javascript
const vaultName = fm.fileName(vault, true);
const relativePath = notePath.slice(vault.length + 1);
const obsidianURL = "obsidian://open?vault=" +
  encodeURIComponent(vaultName) + "&file=" +
  encodeURIComponent(relativePath);
```

There was one problem: tapping the notification would sometimes open Obsidian and report that the note did not exist, even though the file had been written successfully. Delaying the notification, even by ten seconds, did not reliably solve it. Trying the absolute filesystem path instead opened Obsidian without opening the note.

My working hypothesis is that Obsidian needs to return to the foreground before it recognizes files created externally. Waiting while it is in the background does not necessarily help.

The solution was another very small shortcut, called _Open Obsidian Note_, with three actions:

1.  Open App: Obsidian.
2.  Wait: 2 seconds.
3.  Open URLs: Shortcut Input.

The notification now launches this shortcut instead of opening the Obsidian URI directly:

```javascript
const launcherURL = "shortcuts://run-shortcut?name=" +
  encodeURIComponent(CONFIG.openNoteShortcut) +
  "&input=text&text=" + encodeURIComponent(obsidianURL);
```

The shortcut receives the original URI as text, brings Obsidian to the foreground, waits, and then opens the note. The two levels of URL encoding are intentional: the Obsidian URI is itself a parameter of the Shortcuts URI.

This works on my phone, and the success notification can once again be delivered immediately.


## Putting it all together {#putting-it-all-together}

{{< mermaid >}}
flowchart TD
    A["iOS Share Sheet"] --> B["File In\nObsidian\nshortcut"]
    B --> C["Archive to\nObsidian\n(Scriptable)"]
    C --> D["Markdown note\nand attachments"]
    C --> E["Success\nnotification"]
    E -->|"Tap"| F["Open Obsidian\nNote shortcut"]
    F --> G["Open Obsidian"]
    G --> H["Wait 2 seconds"]
    H --> I["Open archived\nnote"]
{{< /mermaid >}}

To reproduce my setup:

1.  Install [Scriptable](https://scriptable.app/) and [Obsidian](https://obsidian.md/), and have a vault accessible on your phone.
2.  Install [the packaged archiving script](https://raw.githubusercontent.com/zzamboni/scriptable-widgets/main/scripts/Archive%20to%20Obsidian.scriptable), or copy the JavaScript source into Scriptable.
3.  In Scriptable's settings, create a file bookmark named `ObsidianVault` pointing to the vault root. Adjust the folder names in `CONFIG` if desired. The vault directory name should match the name registered in Obsidian.
4.  Create the _File In Obsidian_ dispatcher shortcut described above, enable it in the Share Sheet and select the supported input types.
5.  Create the _Open Obsidian Note_ launcher shortcut. Its name must match `openNoteShortcut` in the script configuration.

The repository also includes a [Sync Widgets](https://github.com/zzamboni/scriptable-widgets/blob/main/Sync%20Widgets.js) utility which downloads my scripts from GitHub and backs up the previous versions before replacing them. I can now edit the archive implementation on my computer, commit the changes, and run the sync utility on my phone. This made the experiments with notification handling particularly easy.


## The end result {#the-end-result}

The actual day-to-day workflow is now just sharing something, confirming its title and, optionally, tapping a notification. The implementation is ordinary JavaScript, the output is ordinary Markdown and attachments, and the two shortcuts are small enough that I don't mind maintaining them.

It took a bit more work than I expected to get all the pieces talking to each other, but I am very happy with the result. The best part is that I no longer have to think about any of this when I want to file a document away.
