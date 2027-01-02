+++
title = "Giving literate configuration posts meaningful last-updated dates"
author = ["Diego Zamboni"]
summary = "I use the Git history of an included configuration file to determine its last-updated date, and a small Org export filter to pass it on to Hugo."
date = 2027-01-02T00:00:00+01:00
tags = ["blogging","hugo","orgmode","emacs","git","literateconfig","blowfish"]
draft = true
creator = "Emacs (Org mode + ox-hugo)"
featureimage = "img/generated/2027-01-02-meaningful-last-updated-dates-for-literate-configuration-posts.webp"
+++

Some of the oldest articles on this website are also among the ones I update most frequently. For example, [my Doom Emacs configuration]({{< relref "my-doom-emacs-configuration-with-commentary" >}}) is an article I originally published in 2020. Its contents are included directly from the `doom.org` file in my working configuration, so every time I export the article I can publish the current version of the file.

I want readers to see two different dates: when I originally published the article, and when the configuration it describes was last updated. Setting the latter to the current date every time I export would be misleading. For a while I used the modification time of the included file, but this can change simply because I checked out the repository on a different machine. Neither date necessarily tells me when the contents actually changed.


## Getting the date from Git {#getting-the-date-from-git}

All of my literate configurations are in Git repositories anyway, so I can ask Git for the most recent commit affecting the specific source file. For example, from the root of my Doom configuration:

```sh
git log -1 --follow --format=%at -- doom.org
```

The `-1` option limits the result to one commit, `--follow` follows the history across renames, and `-- doom.org` restricts the search to that file. The format `%at` returns the author timestamp as seconds since the Unix epoch. Git distinguishes this from the committer timestamp (`%ct`): the latter may change when a commit is rebased or reapplied, while the author timestamp commonly preserves when the change was originally made. For this purpose I prefer the author date.

I now have this [helper in my Emacs configuration](https://github.com/zzamboni/dot-doom/blob/main/doom.org):

```emacs-lisp
(defun zz/org-git-file-update-time (file &optional date-format)
  "Return the last Git commit date of FILE."
  (let* ((file (file-truename (expand-file-name file)))
         (default-directory (file-name-directory file))
         (timestamp (car (process-lines
                          "git" "log" "-1" "--follow"
                          "--format=%at" "--"
                          (file-name-nondirectory file)))))
    (unless timestamp
      (user-error "No Git commit found for %s" file))
    (format-time-string (or date-format "%B %e, %Y")
                        (seconds-to-time (string-to-number timestamp)))))
```

It expands the filename (including `~` and symbolic links), runs Git in the directory containing the file, and converts the timestamp to a date in the requested format. It deliberately signals an error if there is no commit to use. This measures the last recorded change in Git; uncommitted edits won't be reflected in the date, and formatting uses my Emacs process's local time zone.


## Passing the date to Hugo {#passing-the-date-to-hugo}

In my website's Org source I have the following macro definition:

```org
#+macro: updatetime (eval (zz/org-git-file-update-time $1))
```

And in the property drawer of the Doom configuration article I use:

```org
:export_hugo_lastmod: {{{updatetime(~/.doom.d/doom.org)}}}
:export_hugo_custom_front_matter+: :showDateUpdated true
```

The macro works in ordinary Org text, but there is a small catch: Org does not expand macros in property drawers in the same way. To get a date into Hugo's front matter, I use an options filter during export:

```emacs-lisp
(defun zz/org-hugo-expand-lastmod (info backend)
  "Resolve updatetime expressions in Hugo's lastmod metadata."
  (when (eq backend 'hugo)
    (let ((value (plist-get info :hugo-lastmod)))
      (when (and (stringp value)
                 (string-match
                  "\\`{{{updatetime(\\(.+\\))}}}\\'" value))
        (setq info
              (plist-put info :hugo-lastmod
                         (zz/org-git-file-update-time
                          (match-string 1 value) "%Y-%m-%d"))))))
  info)

(add-hook 'org-export-filter-options-functions
          #'zz/org-hugo-expand-lastmod)
```

The filter runs only for the Hugo export backend. It checks for the `updatetime` expression in `:hugo-lastmod`, extracts the file path, and replaces the expression in the export options with the ISO date (`YYYY-MM-DD`). This happens in the export data, so the property in my Org source stays intact and will be evaluated again the next time I export.

The resulting Markdown has a `lastmod` field in its front matter, alongside the original `date`. The `showDateUpdated` setting tells my Blowfish theme to display the update date on the article. I use the same mechanism for my Doom Emacs, older Emacs, Hammerspoon, and Elvish configuration articles, each pointing to its own source file.

This also means I can re-export these articles as often as I like without making them appear artificially recent. As long as I export the same committed version of the source file, the date stays the same. I still have to export the article and deploy the site to make a newer date visible.
