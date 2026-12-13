# StreamGear

StreamGear is a self-hosted inventory app for livestream equipment. Operators photograph asset labels on their phones, review the detected number and submit one room at a time. Unlabeled equipment and host photos have separate capture flows. The room workbook includes photos and can be saved directly on the phone.

1. Start MySQL, the FastAPI backend and the web interface using the [installation guide](docs/install.md).
2. Visit `/admin/` on the host to manage rooms. Open `/h5/` on a phone connected to the same network.
3. Start a batch, claim a demo room and try a [synthetic barcode](samples/demo-label-01.jpg). Submit the room to download its workbook.

[Illustrated walkthrough](README.md) · [Example workbook](docs/examples/演示库房_盘点表.xlsx) · [Verification](qa/verification.md) · [Architecture](portfolio/architecture.svg)

## License

Released under the [MIT License](LICENSE). Third-party components and models keep their own licenses, see [third-party notices](THIRD_PARTY.md).
