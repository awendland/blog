# Footer easter egg (`ink`)

The footer has a small interactive flourish that the page assembles at runtime.
Its logic is intentionally not readable in the shipped site, nor in this source
tree: what ships is obfuscated and generated at build time.

The readable source and its generator are committed only as `scripts/ink.age`,
encrypted with [`age`](https://github.com/FiloSottile/age). You need the private
key — kept out of this repo — to read or rebuild it. With the key:

    scripts/ink.sh /path/to/ink-key.txt

That decrypts the source, rebuilds the generated files, and re-encrypts. The
blob contains its own README with the details. Without the key, leave the
generated files (`assets/js/ink.js` and the footer art) untouched; plain `hugo`
ships them as-is.
