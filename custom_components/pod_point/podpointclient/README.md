# Bundled Pod Point client

An unmodified copy of [`podpointclient-niknakk`](https://github.com/NikNakk/podpointclient)
2.0.0b2, a fork of [`podpointclient`](https://github.com/mattrayner/podpointclient).
See `LICENSE`.

Both packages install a module named `podpointclient`, so installing one overwrites the
other, and Home Assistant does not notice. Bundling this one lets users move between
this integration and the upstream one.

Make changes in the client's own repository, then replace the files here.
