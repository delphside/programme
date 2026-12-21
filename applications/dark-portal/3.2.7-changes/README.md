# Change documents

Dark Portal's change documents: the working documents for one parent project
each, such as its test design specification. Where each kind of document goes,
and when it changes, is
[1.2 §2.4](../../../docs/1.2-change-lifecycle.md#24-where-a-document-lives-about-the-work-or-a-product-of-it).

## Where they are

Each parent project with change documents has a folder here, as
[1.2 §2.4](../../../docs/1.2-change-lifecycle.md#which-document-goes-where)
says. A work package's documents go in its parent's folder.

| Folder | Project |
| --- | --- |
| [`5-dark-portal-v1/`](5-dark-portal-v1/) | delphside/dark-portal#5 *MAIN PROJECT: Dark Portal v1* |

## Conventions

**Dark Portal's change documents follow
[Tile Lite Elite's conventions](../../tile-lite-elite/3.1.7-changes/README.md#conventions)**,
with these differences:

- What stays true once a change ships goes into Dark Portal's own `5.x`
  documents, in [its repository](https://github.com/delphside/dark-portal), in
  place of the `4.x`. Tile Lite Elite's *4.1.0 Rules* is Dark Portal's
  *5.1.0 Requirements*.
- The agreed design is in the `5.x` documents, drafts until
  delphside/dark-portal#7 merges, and in the *Design* table of the parent's
  issue body, delphside/dark-portal#5 *MAIN PROJECT: Dark Portal v1*, for what
  they do not yet cover. It moves into the `5.x` documents as the code lands.
