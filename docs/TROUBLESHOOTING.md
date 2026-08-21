# Troubleshooting

Ordered roughly by how often each one comes up.

- [The GPU is not detected](#the-gpu-is-not-detected)
- [The model server never becomes ready](#the-model-server-never-becomes-ready)
- [Out of memory](#out-of-memory)
- [The model download fails or asks for a licence](#the-model-download-fails-or-asks-for-a-licence)
- [The app link does not open](#the-app-link-does-not-open)
- [A live panel stays empty](#a-live-panel-stays-empty)
- [The notebook gets slow while streaming](#the-notebook-gets-slow-while-streaming)
- [A port is already in use](#a-port-is-already-in-use)
- [The answer is nonsense](#the-answer-is-nonsense)
- [A container is left running](#a-container-is-left-running)
- [Still stuck](#still-stuck)

---

## The GPU is not detected

The first step of every notebook prints what it found. If it reports no XPU:

```bash
# 1. Is the device there?
ls -l /dev/dri/renderD*

# 2. Can your user reach it?
groups | grep render

# 3. Does PyTorch see it?
python -c "import torch; print(torch.xpu.is_available(), torch.xpu.device_count())"
```

- No `renderD*` device → the driver is not loaded. Reinstall it following
  [SETUP.md](SETUP.md#1-install-the-gpu-driver).
- Device present but you are not in the `render` group →
  `sudo usermod -aG render $USER`, then log out and back in.
- PyTorch reports `False` → you are probably on a build for a different
  accelerator. Check with `python -c "import torch; print(torch.__version__)"`;
  it should end in `+xpu`. A CUDA build in the same environment will shadow it.

## The model server never becomes ready

Most demos start a container and poll it until it answers. If that times out,
the notebook prints the container's own log — read it first, the cause is
usually in the last twenty lines. To look again yourself:

```bash
docker ps -a                    # find the container name
docker logs --tail 80 <name>
```

Common causes:

| In the log | Cause | Fix |
|---|---|---|
| `Cannot connect to the Docker daemon` | Docker is not running, or your user cannot use it | `sudo systemctl start docker`; add yourself to the `docker` group |
| Download progress that stops | Slow or proxied network | Let it finish; the weights are cached. Behind a proxy, see [SETUP.md](SETUP.md#behind-a-proxy) |
| `401` / `403` / `gated repo` | The model needs a licence accepted | See [below](#the-model-download-fails-or-asks-for-a-licence) |
| `out of memory` while loading | The model does not fit | See [below](#out-of-memory) |
| `no kernel image is available` | The container image does not match your driver | Use the demo's default image (each demo's page lists it) |

Give a first run time. Pulling an image and downloading a multi-gigabyte model
takes several minutes on a good connection.

## Out of memory

Symptoms: the container dies during load, or the notebook reports an allocation
failure.

1. **Run one demo at a time.** A model from a previous demo may still hold the
   card. Run the earlier notebook's last cell, or `docker ps` then
   `docker stop <name>`.
2. **Pick a smaller model.** Every demo's dropdown lists a compact option and
   which card it fits. The demo's page has the same table.
3. **Check what is actually free** before starting:

   ```bash
   xpu-smi stats -d 0        # if xpu-smi is installed
   docker ps                 # anything still serving a model?
   ```
4. **Close other GPU consumers** — another notebook kernel, a desktop
   compositor under load, a stray container.

A model needs noticeably more memory than its file size, for the KV cache and
activations. The per-demo tables account for this.

## The model download fails or asks for a licence

Llama, Gemma and a few others are gated: you must accept their terms on the
model page before downloading. The notebook prints the exact model id.

1. Open `https://huggingface.co/<model-id>` and accept the licence.
2. Provide a read token — either `hf auth login` in a terminal, or paste it into
   the notebook's token box (a password field; it is never printed or saved).

Or sidestep it: choose one of the Apache-2.0 models in the same dropdown. They
need no account.

## The app link does not open

Each demo prints a local address such as `http://localhost:7860` and, when it
can, a temporary public link.

- **Working on a remote machine?** `localhost` means *your* machine. Forward the
  port: `ssh -L 7860:localhost:7860 <user>@<gpu-machine>`.
- **No public link appeared?** It needs an outbound connection that your network
  may block. The demo checks first and says so rather than hanging. The local
  address and the inline notebook panel still work.
- **Every demo also has an inline panel** in the notebook itself, which needs no
  ports at all.

## A live panel stays empty

If a streaming panel renders nothing while the run clearly works, the notebook
interface is probably not re-rendering an updated display. Restart the kernel and
run again; if you are viewing the notebook in a browser tab that has been open a
long time, reload the page first.

## The notebook gets slow while streaming

Sending an image and a growing block of text to the browser together can push a
lot of data on every token. The demos avoid this — the image preview is sent once
as a downscaled JPEG, separately from the streaming text, and repaints are
throttled. The model still receives the full-quality image.

If you have edited a notebook and it becomes sluggish, check that you have not
put an image and streaming text into a single HTML block that is reassigned on
every token.

## A port is already in use

The notebooks pick a free port automatically, so this normally resolves itself.
If a specific port is stuck:

```bash
docker ps                       # a container still bound to it?
ss -tlnp | grep <port>          # or another process
```

Stop the offending container with `docker stop <name>`.

## The answer is nonsense

If a model produces repetitive or garbled text, the usual cause is a mismatch
between the model and the serving engine version. Each demo is pinned to the
container image it was verified against — the versions differ between demos
deliberately, and a newer image is not automatically better for a given model.

If you have typed a different image into the notebook, put the default back. Each
demo's page lists it.

## A container is left running

Every notebook's last cell stops what it started. If a kernel was interrupted
before that:

```bash
docker ps                       # see what is running
docker stop <name>
```

Container names are printed by the notebook when it starts them.

---

## Still stuck

Include this when you ask for help — it is almost always what is needed to
answer:

```bash
# Software versions
python -c "import torch; print('torch', torch.__version__, 'xpu', torch.xpu.is_available())"
docker --version

# GPU and driver
ls -l /dev/dri/renderD*
xpu-smi discovery 2>/dev/null || echo "xpu-smi not installed"

# What is running
docker ps -a

# The failing container's log
docker logs --tail 80 <container-name>
```

Plus: which demo, which model you selected, and the first error line — not just
the last.
