+++
title = "Unit testing my personal Emacs configuration"
author = ["Diego Zamboni"]
summary = "What I am learning about testing my own Emacs Lisp code with ERT, from isolated Org buffers to checking that destructive editing commands are safe."
date = 2027-01-02T00:00:00+01:00
tags = ["emacs","orgmode","doom","emacslisp","testing","howto"]
draft = true
creator = "Emacs (Org mode + ox-hugo)"
featureimage = "img/generated/2027-01-02-unit-testing-my-personal-emacs-configuration.webp"
+++

My [literate Doom Emacs configuration]({{< relref "my-doom-emacs-configuration-with-commentary" >}}) has grown to include quite a bit of Emacs Lisp of my own. Some of it is simple configuration, but some of it manipulates Org documents, generates heading IDs, and is involved in publishing this website. Until recently, my main way of testing this code was to use it. This works reasonably well until I change something and break a case I don't happen to exercise that day.

I have been adding a [set of regression tests](https://github.com/zzamboni/dot-doom/tree/main/tests) to my configuration. Writing tests for Emacs Lisp is something I am still learning, so I thought I would use a couple of examples from my own setup to explain how they work.


## What exactly is an ERT test? {#what-exactly-is-an-ert-test}

Emacs comes with ERT (Emacs Lisp Regression Testing). There is no need to install another test framework. The macro `ert-deftest` defines and registers a named test. Inside it, I set up some initial conditions, call the code I want to test, and assert that the result is what I expect. In the test definition below, the empty parentheses after the name are the argument list (ERT tests do not take arguments).

One example from my [Org safety tests](https://github.com/zzamboni/dot-doom/blob/main/tests/org-safety.el) checks the generation of human-readable heading IDs. The titles `A+B` and `A B` both turn into the same base ID, so the second heading needs a different one:

```emacs-lisp
(ert-deftest zz/org-custom-id-title-collision ()
  (with-temp-buffer
    (org-mode)
    (insert "* A+B\n* A B\n")
    (goto-char (point-min))
    (should (equal (zz/org-custom-id-get-create) "a-b"))
    (re-search-forward "^\\* A B$")
    (should (equal (zz/org-custom-id-get-create) "a-b-2"))))
```

There are several interesting things going on in these few lines:

-   `with-temp-buffer` creates an empty buffer, makes it current for the duration of its body, and kills it afterwards, even if a test fails. I can edit it without touching an actual Org file.
-   `org-mode` gives that buffer the real Org functionality. I am testing my helper against Org itself.
-   `insert` creates the test data, and `goto-char` and `re-search-forward` put point where the command expects to be. The position of point matters as much as the contents of the buffer.
-   `should` is an assertion: it evaluates its argument and fails the test if the result is `nil`. Here `equal` compares two strings. ERT reports the failed assertion and its values, which is much more useful than just noticing that something didn't work.

Notice that the test doesn't calculate the expected ID using the same algorithm as the code under test. I specify the expected behavior directly. If I change the implementation later, this should still be a valid test.


## Testing things that should not happen {#testing-things-that-should-not-happen}

A lot of Emacs Lisp works by modifying the current buffer or shared variables. Checking the return value may only tell me part of the story. My ID tests also check that existing anchors remain intact after renaming a heading, that IDs are unique even when the buffer is narrowed, and that creating a `CUSTOM_ID` doesn't modify Org's global ID database. The last test uses `let` to temporarily bind the Org ID variables, with a fresh hash table containing a known entry. After the call, it checks that the entry is still there and that no new ones were added. The temporary bindings also keep the test away from my real ID cache.

Another command I use regenerates an Org document from its parsed structure. It should refuse to work on a narrowed buffer (otherwise I risk losing some of my document), leave the buffer alone if I cancel, and allow me to undo a successful rewrite. Here is the undo test:

```emacs-lisp
(ert-deftest zz/org-reformat-is-undoable ()
  (with-temp-buffer
    (org-mode)
    (insert "* Before\nOriginal.\n")
    (buffer-enable-undo)
    (setq buffer-undo-list nil)
    (let ((before (buffer-string)))
      (cl-letf (((symbol-function 'y-or-n-p) (lambda (&rest _) t))
                ((symbol-function 'org-element-interpret-data)
                 (lambda (&rest _) "* After\nReformatted.\n")))
        (zz/org-reformat-buffer))
      (should (equal (buffer-string) "* After\nReformatted.\n"))
      (undo-boundary)
      (undo-only 1)
      (should (equal (buffer-string) before)))))
```

The `cl-letf` form is particularly useful. For the duration of its body, it replaces the function definitions specified by `symbol-function`. In this case `y-or-n-p` always returns `t`, simulating a Yes answer, and the Org renderer returns a predetermined string. Both definitions are restored afterwards. This technique is often called stubbing: it gives me control over the dependencies of the function I am testing. I explicitly enable undo in the temporary buffer, check that the rewrite happens, and then undo it and check that the original text is restored.

This test checks the editing and undo behavior, not the accuracy of Org's renderer. Other tests use `should-error` (which can also check the error type) to verify that unsafe operations are rejected, or simulate a write failure to check that the original text is restored.


## Making it easy to run the tests {#making-it-easy-to-run-the-tests}

I don't want to start my entire Doom session just to test a few functions. My quick suite loads the relevant definitions directly from the generated `config.el`, using a [small helper](https://github.com/zzamboni/dot-doom/blob/main/tests/test-helper.el). It also tangles a temporary copy of `doom.org` using Org Babel and compares the generated files with the checked-in ones, so I know I am testing the code that corresponds to my literate source.

From the configuration checkout:

```sh
./tests/run.sh quick
```

This runs a clean batch Emacs with `-Q` and returns a nonzero exit status if a test fails. When I ran it on January 1, all 12 tests passed. There are also `hugo` and `completion` suites that run in a separate Doom process to exercise the actual package integrations. I still need to try commands interactively, particularly for UI and completion behavior.

What I like about this approach is that each tricky bug can turn into a small, reproducible example. I don't need to test every setting in my Emacs configuration. I can start with the functions whose failure would be particularly annoying or dangerous, and build up a set of examples that also documents what those functions are supposed to do.
