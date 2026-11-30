# Change documents

Dark Portal's change documents: the working documents for one change each,
such as its test design specification. Where each kind of document goes, and
when it changes, is
[1.2 §2.4](../../../docs/1.2-change-lifecycle.md#24-where-a-document-lives-about-the-work-or-a-product-of-it).

What stays true once a change ships goes into Dark Portal's own `5.x`
documents, in
[its repository](https://github.com/delphside/dark-portal).

## Where they are

A parent project with change documents has a folder here, named
`<issue>-<name>/`. A work package has no folder of its own.

| Folder | Project |
| --- | --- |
| [`5-dark-portal-v1/`](5-dark-portal-v1/) | delphside/dark-portal#5 *MAIN PROJECT: Dark Portal v1* |

## Conventions

Dark Portal's change documents follow
[Tile Lite Elite's conventions](../../tile-lite-elite/3.1.7-changes/README.md#conventions),
with the `5.x` documents in place of the `4.x`, and one exception: until Dark
Portal has `5.x` documents, its whole agreed design lives in the folder
[`5-dark-portal-v1/`](5-dark-portal-v1/) and the body of
delphside/dark-portal#5 *MAIN PROJECT: Dark Portal v1*, and moves into the
`5.x` documents as the code lands.
