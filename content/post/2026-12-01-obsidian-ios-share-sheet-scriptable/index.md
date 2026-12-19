+++
title = "Building an iOS Share Sheet integration for Obsidian with Scriptable"
author = ["Diego Zamboni"]
summary = "How I built a Share Sheet action to archive documents, images, links and text directly from iOS into my Obsidian vault."
date = 2026-12-13T17:00:00+01:00
tags = ["pkm", "obsidian", "ios", "scriptable", "shortcuts", "automation", "howto"]
draft = false
creator = "Emacs (Org mode + ox-hugo)"
featureimage = "img/generated/2026-12-01-obsidian-ios-share-sheet-scriptable.webp"
+++

As part of moving my digital filing cabinet to [Obsidian](https://obsidian.md/), I wanted to preserve (and improve) one of the most important aspects of my previous setup: being able to file something from my phone with as little friction as possible. Whether it's a PDF invoice, a screenshot, a webpage or a piece of text, they should all be equally easy to archive.

To this effect, I built a single action called _File In Obsidian_ in the iOS Share Sheet: I select it, edit the suggested title if necessary, and the document is filed in my vault. A notification confirms that the operation succeeded, and tapping it opens the newly created note in Obsidian. My existing vault synchronization mechanism takes care of getting it to my other devices.

Getting there required setting up some plumbing, but the resulting setup is quite simple to use and to maintain.

{{< gallery figureClass="grid-w25" >}}
{{< figure src="obsidian-sharing-1.png" caption="<span class=\"figure-number\">Figure 1: </span>Sharing a PDF file to Obsidian: sharing sheet" >}}

{{< figure src="obsidian-sharing-2.png" caption="<span class=\"figure-number\">Figure 2: </span>Sharing a PDF file to Obsidian: entering the title" >}}

{{< figure src="obsidian-sharing-3.png" caption="<span class=\"figure-number\">Figure 3: </span>Sharing a PDF file to Obsidian: click notification to open new note in Obsidian" >}}

{{< figure src="obsidian-sharing-4.png" caption="<span class=\"figure-number\">Figure 4: </span>Sharing a PDF file to Obsidian: new note in Obsidian" >}}
{{< /gallery >}}


## Using Scriptable {#using-scriptable}

Much of this would be doable with default [Shortcuts](https://support.apple.com/guide/shortcuts/welcome/ios), but I've always disliked that Shortcuts require graphical editing. Particularly as the logic grows, I find it much easier to edit the code on my computer. [Scriptable](https://scriptable.app/) lets me write JavaScript on iOS and provides APIs for working with files, presenting dialogs, receiving shared content and scheduling notifications. I already use it for some home-screen widgets, so I added the archiving script to my [Scriptable repository](https://github.com/zzamboni/scriptable-widgets).

A couple of simple Shortcuts are needed for iOS integration, but Scriptable handles all the archiving logic, and Obsidian handles the resulting notes. There is no server or Obsidian plugin required for the capture itself.


## What the script does {#what-the-script-does}

The complete implementation is in [Archive to Obsidian.js](https://github.com/zzamboni/scriptable-widgets/blob/main/scripts/Archive%20to%20Obsidian.js). It accepts files, images, URLs and plain text, suggests a title based on the input, and prompts the user to confirm or edit it.

{{< tip >}}
If you already have Scriptable installed, you can download the script  [Archive to Obsidian.scriptable](https://github.com/zzamboni/scriptable-widgets/releases/download/v2026-12-13/Archive.to.Obsidian.scriptable) and then share the downloaded file with Scriptable to install it.

{{< feature-grid >}}
{{< scriptable icon="" title="Archive to Obsidian" url="https://github.com/zzamboni/scriptable-widgets/releases/download/v2026-12-13/Archive.to.Obsidian.scriptable" image="/img/shortcut-icons/file-in-obsidian.png" title2="" />}}
{{< /feature-grid >}}
{{< /tip >}}

The following configuration block is at the top of the script:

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

The bookmark gives Scriptable access to the root of my vault (more details below). The script creates a Markdown note in `Document Archive`, saves any attachments in `Attachments`, and inserts relative Markdown links (or embeds for supported media). It preserves the original format of shared files.

For example, a PDF might produce the following note, named `2026-12-13 Electricity bill.md`:

```markdown
---
Created: 2026-12-13T15:03:28
Updated: 2026-12-13T15:03:28
---

![2026-12-13 Electricity bill.pdf](../Attachments/2026-12-13%20Electricity%20bill.pdf)
```

The script also handles filename collisions, attempts to remove copied attachments if archiving fails, and has an optional debug mode.


## Connecting it to the Share Sheet {#connecting-it-to-the-share-sheet}

Scriptable has a native Share Sheet action, but it requires selecting first _Run Script_ and then choosing the script. I wanted a dedicated action for reduced friction, which resulted in the need for the first integration shortcut.

{{< feature-grid >}}
{{< shortcut icon="" title="File in Obsidian" url="https://www.icloud.com/shortcuts/3816bf95b7de4dcaae7ab3006c478468" image="/img/shortcut-icons/file-in-obsidian.png" />}}
{{< /feature-grid >}}

The _File In Obsidian_ shortcut accepts shared content and dispatches it to the same Scriptable script, passing the input with the appropriate type (Files, URLs, Images, etc.)

In case you are interested, I use the following settings on all three _Run Script_ actions:

-   _Open When Run_: enabled, since the current implementation uses an interactive title dialog and a file bookmark created in the Scriptable app. A side effect of this is that Scriptable comes to the front while the script is running (as seen in the second screenshot above), but it sends you back to the original application at the end.
-   _Allow Long Running_: enabled, otherwise the action can time out while I am editing the title. On my iOS version this also produces a brief progress indicator in the Dynamic Island (a seen in the third screenshot above). I haven't found a way to avoid this.

I also enabled _Allow Sharing Large Amounts of Data_ under Settings → Apps → Shortcuts → Advanced as a precaution for large attachments, although I have not established that it is necessary. If Scriptable's scripts disappear when away from Wi-Fi, check that iCloud Drive is enabled under Settings → Cellular: disabling it was the cause in my case.

{{< gallery >}}
{{< figure src="scriptable-run-settings.png" caption="<span class=\"figure-number\">Figure 5: </span>Settings used for the \"Run Script\" action in the _File in Obsidian_ Shorcut." >}}

{{< figure src="shortcuts-setting-large-data.png" caption="<span class=\"figure-number\">Figure 6: </span>Allow Sharing Large Amount of Data in Shortcuts settings." >}}

{{< figure src="cellular-icloud-drive-setting.png" caption="<span class=\"figure-number\">Figure 7: </span>Enable iCloud Drive in Cellular settings to prevent Scriptable scripts disappearing when you are not on Wi-Fi." >}}
{{< /gallery >}}


## Opening the archived note {#opening-the-archived-note}

Scriptable's [Notification API](https://scriptable.app/docs/reference/notification/) has an `openURL` property, and [Obsidian has a URI scheme](https://help.obsidian.md/uri) for opening a particular note. We combine this to produce a notification that, when tapped, opens the new note in Obsidian:

```javascript
const vaultName = fm.fileName(vault, true);
const relativePath = notePath.slice(vault.length + 1);
const obsidianURL = "obsidian://open?vault=" +
  encodeURIComponent(vaultName) + "&file=" +
  encodeURIComponent(relativePath);
```

There was one problem with this simple approach: tapping the notification would sometimes open Obsidian and report that the note did not exist, even though the file had been written successfully. Delaying the notification did not reliably solve it. My hypothesis is that Obsidian needs to return to the foreground before it recognizes files created externally.

The solution was another very small shortcut, called _Open Obsidian Note_.

{{< feature-grid >}}
{{< shortcut icon="" title="Open Obsidian Note" url="https://www.icloud.com/shortcuts/4edd6b021cde4264a0a05f838abb3d8c" image="/img/shortcut-icons/open-obsidian-note.png" />}}
{{< /feature-grid >}}

This Shortcut is very simple it only has three actions:

1.  Open App: Obsidian.
2.  Wait: 2 seconds.
3.  Open URLs: Shortcut Input.

The notification now launches this shortcut instead of opening the Obsidian URI directly:

```javascript
const launcherURL = "shortcuts://run-shortcut?name=" +
  encodeURIComponent(CONFIG.openNoteShortcut) +
  "&input=text&text=" + encodeURIComponent(obsidianURL);
```

The shortcut receives the original URI as text, brings Obsidian to the foreground, waits, and then opens the note.

This works on my phone, and the success notification can once again be delivered immediately.


## Putting it all together {#putting-it-all-together}

{{< mermaid >}}
flowchart TD
    A["iOS Share Sheet"] --> B["File In\nObsidian\nshortcut"]
    B --> C["Archive to\nObsidian\n(Scriptable)"]
    C --> D["New Markdown\nnote and\nattachments"]
    C --> E["Success\nnotification"]
    E -->|"Tap"| F["Open Obsidian\nNote shortcut"]
    F --> G["Open Obsidian"]
    G --> H["Wait 2 seconds"]
    H --> I["Open archived\nnote"]
{{< /mermaid >}}

To reproduce my setup:

1.  Install [Scriptable](https://scriptable.app/) and [Obsidian](https://obsidian.md/), and have a vault accessible on your phone.
2.  Install the script: download  [Archive to Obsidian.scriptable](https://github.com/zzamboni/scriptable-widgets/releases/download/v2026-12-13/Archive.to.Obsidian.scriptable) and share it to Scriptable, or copy the JavaScript source into Scriptable.
3.  In Scriptable's settings, create a file bookmark named `ObsidianVault` pointing to the vault root: _Settings_ -&gt; _File Bookmarks_, then click "+", _Pick Folder_ and navigate to _On my Phone_ -&gt; _Obsidian_ -&gt; Your vault name.
4.  Adjust the folder names in `CONFIG` (at the top of the script in Scriptable) if desired. The vault directory name should match the name registered in Obsidian.
5.  Download the _File In Obsidian_ dispatcher shortcut described above, enable it in the Share Sheet and select the supported input types.
6.  Download the _Open Obsidian Note_ launcher shortcut. Its name must match `openNoteShortcut` in the script configuration.


## The end result {#the-end-result}

The actual day-to-day workflow is now just sharing something, confirming its title and, optionally, tapping a notification. The implementation is ordinary JavaScript, the output is ordinary Markdown and attachments, and the two shortcuts are small enough that I don't mind maintaining them.

It took a bit more work than I expected to get all the pieces talking to each other, but I am very happy with the result. The best part is that I no longer have to think about any of this when I want to file a document away.
