+++
title = "Goodbye org-download: native image attachments in Org mode"
author = ["Diego Zamboni"]
summary = "How I modernized my media-capture setup in Org-mode."
date = 2026-12-21T18:44:00+01:00
publishDate = 2026-12-29T15:00:00+01:00
tags = ["emacs", "orgmode", "doom", "blogging", "howto"]
draft = false
creator = "Emacs (Org mode + ox-hugo)"
featureimage = "img/generated/2026-10-31-native-image-attachments-in-org-mode.webp"
series = ["My website setup"]
series_order = 3
+++

A few years ago I [wrote about inserting screenshots into Org documents]({{< relref "2020-08-09-how-to-insert-screenshots-in-org-documents-on-macos" >}}) using `org-download` and `pngpaste`. That setup served me well, but my image-handling configuration gradually acquired wrappers for choosing filenames, copying existing files, and formatting links, and it felt increasingly fragile and disjoint.

I recently revisited it and found that native Emacs and Org functionality now covers the parts I actually use. My new setup combines `org-attach` for storage, `yank-media` for clipboard images, and a small helper that chooses between pasting an image and yanking text so I can use `C-y` in both cases.


## One attachment directory per post {#one-attachment-directory-per-post}

Most of my Org writing happens as part of this blog, which I keep in a single Org file. Each post is a subtree, often with several child headings. I want an image inserted anywhere inside a post to "belong" to that post.

First, I configure the Org-mode attachment directory to be relative to the Org document:

```emacs-lisp
(setq org-attach-id-dir "attachments/")
```

Org partitions ID-based attachments into directories under that location. With attachment inheritance enabled, Org-mode traverses heading upwards until it finds a heading with an `ID` property and uses it instead of requiring a new directory for every subsection. My [new-post capture template]({{< relref "/post/my-doom-emacs-configuration-with-commentary/index.md#capture-template-for-new-blog-posts" >}}) already supplies an `ID`, and Org can create one when needed elsewhere.

Here is the `org-attach` configuration block from [my Doom configuration]({{< relref "my-doom-emacs-configuration-with-commentary" >}}):

```emacs-lisp
(after! org
  (setq org-attach-use-inheritance t            ;; Inherit ID from higher headings, that way I can have a single ID per blog post
        org-attach-preferred-new-method 'id     ;; Create a new ID when needed
        org-attach-auto-tag nil                 ;; Do not add the ATTACH tag to headings
        org-yank-dnd-method 'attach             ;; Attach by default without asking for drag-and-drop
        org-yank-image-file-name-function 'org-yank-image-read-filename   ;; Ask for filename when attaching something
        org-image-actual-width nil              ;; Flexible image width, with a...
        org-image-max-width 300                 ;; ...maximum for inlined images in org buffers
  ))
```

{{< note >}}
The image-width settings only affect previews in the Org buffer, they do not prescribe the image size on the website.
{{< /note >}}

An inserted link looks like this:

```org
[[attachment:screenshot.png]]
```

The link stays readable without exposing the ID-based directory layout. The attachment files still need to travel with the source, so I commit them alongside the Org document, and `ox-hugo` knows how to resolve the attachment links and put the exported files in the right place when exporting the post. My previous setup automatically added a timestamp to the filename because all attachments shared a single directory, but with `org-attach` filenames are already separated by heading, so I now use a plain descriptive filename.


## Making C-y do the right thing {#making-c-y-do-the-right-thing}

I added a bit of custom code to handle a small usability problem: I want `C-y` to paste an image when the clipboard contains one, and to behave like an ordinary Org yank otherwise.

```emacs-lisp
(defun zz/org-smart-yank (&optional arg)
  "Yank normally, or use `yank-media' for clipboard images."
  (interactive "P")
  (let ((targets (and (display-graphic-p)
                      (gui-get-selection 'CLIPBOARD 'TARGETS))))
    (if (and (not arg)
             (seq-some
              (lambda (type)
                (string-match-p
                 "^image/\\(png\\|jpeg\\|webp\\|gif\\)$"
                 (format "%s" type)))
              (append targets nil)))
        (yank-media)
      (org-yank arg))))

(after! org
  (map! :map org-mode-map
        "C-y" #'zz/org-smart-yank))
```

In graphical Emacs (my `about-emacs` reports _GNU Emacs 31.1 (build 1, x86_64-redhat-linux-gnu, GTK+ Version 3.24.52, cairo version 1.18.6) of 2026-11-01_), this checks the clipboard's advertised formats for PNG, JPEG, WebP, or GIF. If it finds one, it invokes `yank-media`, which uses Org's media handling. Otherwise it calls `org-yank`. A prefix argument, `C-u C-y`, forces the latter path when the clipboard offers both an image and text.

This relies on graphical clipboard support and an Emacs/Org combination that provides `yank-media` and the image-yank options above. When diagnosing a problem, `M-x yank-media` is a useful way to try the media-paste path directly.

Another issue I encountered: to display inline images, the link description must be empty, but by default Org adds a link text with the filename, so I added a custom _advice_ around the function that handles this, to remove the description:

```emacs-lisp
(after! org
  (defun zz/org-yank-image-without-description (handler &rest args)
    "Run image HANDLER with bare links suitable for inline image export."
    (let ((formatter (symbol-function 'org-link-make-string-for-buffer)))
      (cl-letf (((symbol-function 'org-link-make-string-for-buffer)
                 (lambda (link &optional _description interactive-p)
                   (funcall formatter link nil interactive-p))))
        (apply handler args))))
  (advice-add 'org--image-yank-media-handler :around
              #'zz/org-yank-image-without-description))
```


## The everyday workflow {#the-everyday-workflow}

Most commonly I copy an image (for example by taking a screenshot), move to the right place in the post, press `C-y`, and type a filename. That's it!

There are a few other frequent use cases:

-   Inserting an existing local file: use `org-attach` (`C-c C-a`), choose copy, and then insert the stored attachment link with `C-c C-l`;
-   Inserting a file from a URL:  `org-attach-url` (`C-c l a u`).
-   Drag-and-drop: Dragged files are also handled by `org-attach` with this configuration.

I'm very happy with this new setup! The little custom code I have above simply acts as glue and customization, Org and Emacs handle the storage, link insertion, and media capture. That is a useful reason to revisit an old configuration occasionally: some of the custom code I once needed has become built-in functionality I can simply configure.

You can find the full configuration in [Clipboard images and attachments]({{< relref "/post/my-doom-emacs-configuration-with-commentary/index.md#clipboard-images-and-attachments" >}}) in my Doom Emacs configuration.
