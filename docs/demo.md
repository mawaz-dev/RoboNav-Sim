# Reproduce the simulation and video

From the root of the repository, install requirements-dev.txt and run:

```sh
python -m robonav simulate maps/demo.txt --algorithm astar --output artifacts/demo
python -m robonav compare maps/demo.txt
```

The demo map is 12 rows by 18 columns. The valid A* route contains 25
cardinal steps, with total terrain cost 25. The PNG and GIF show actual
positions from that validated path. Every state is retained in trace.json;
large routes use at most 60 representative frames. To encode the generated
GIF into MP4 with FFmpeg installed:

```sh
ffmpeg -i artifacts/demo/route.gif -vf 'fps=12,scale=trunc(iw/2)*2:trunc(ih/2)*2' -c:v libx264 -pix_fmt yuv420p -crf 31 -movflags +faststart artifacts/demo/route.mp4
```

These media are algorithmic simulation renders, not mocked UI screenshots
or recordings of a physical robot. Running the CLI regenerates them.
