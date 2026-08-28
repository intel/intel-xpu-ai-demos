# Setup

You need this once. After it, every demo in the repository runs with **Run All**.

- [What you need](#what-you-need)
- [1. Install the GPU driver](#1-install-the-gpu-driver)
- [2. Install Docker](#2-install-docker)
- [3. Get the notebooks and start JupyterLab](#3-get-the-notebooks-and-start-jupyterlab)
- [4. Run your first demo](#4-run-your-first-demo)
- [Optional: a Hugging Face account](#optional-a-hugging-face-account)
- [Behind a proxy](#behind-a-proxy)
- [Working on a remote machine](#working-on-a-remote-machine)

---

## What you need

| | |
|---|---|
| **GPU** | An Intel® Arc™ Pro **B50** (16 GB), **B60** (24 GB) or **B70** (32 GB). One card is enough for most demos; a few can spread across several. |
| **Operating system** | Ubuntu Desktop 24.04, 25.10 or 26.04. Other recent Linux distributions generally work. |
| **Docker** | Installed and runnable by your own user account. Most demos serve the model in a container. |
| **Python** | Validated on 3.10–3.13, with `pip`. |
| **Disk** | 60 GB free is comfortable. Model weights are large and are cached after the first download. |
| **Internet** | For the first run only, to download the model and container image. Both are cached, so later runs work offline. |

Which card you have affects which models you can choose, not whether a demo
works. Each notebook detects your GPU and picks a default model that fits it.

---

## 1. Install the GPU driver

Follow Intel's official instructions for your distribution:

**<https://dgpu-docs.intel.com/driver/client/overview.html>**

Then confirm the driver is loaded and your user can reach the GPU:

```bash
# The GPU should be listed as a render device
ls -l /dev/dri/renderD*

# Your user needs to be in the render group
groups | grep -q render && echo "render group OK" || \
  echo "run: sudo usermod -aG render $USER   (then log out and back in)"
```

If `ls` shows no `renderD*` device, the driver is not loaded — recheck the
install guide before continuing.

## 2. Install Docker

```bash
sudo apt-get update && sudo apt-get install -y docker.io
sudo usermod -aG docker "$USER"
```

Log out and back in, then check it works without `sudo`:

```bash
docker run --rm hello-world
```

## 3. Get the notebooks and start JupyterLab

```bash
git clone https://github.com/intel/intel-xpu-ai-demos.git
cd intel-xpu-ai-demos
python -m pip install -r requirements.txt
jupyter lab
```

That installs JupyterLab and a small set of shared helpers. You do **not** need
to install PyTorch, vLLM, or any model library yourself — each notebook checks
for what it needs and installs only what is missing, in its first step.

> If you already have a Python environment with PyTorch for Intel XPU, use it.
> The notebooks detect a working PyTorch and leave it alone; they never downgrade
> or reinstall one that works.

## 4. Run your first demo

Open [`demos/02_hello_world_vllm/`](../demos/02_hello_world_vllm/) and choose
**Run → Run All Cells**.

It will:

1. Check your GPU, driver and Docker, and install any missing Python helpers.
2. Pull the container image (first run only — several minutes).
3. Download the model (first run only).
4. Start the server and wait until it answers.
5. Send one prompt and stream the answer back.
6. Open an interactive app you can keep using.

The first run of any demo spends most of its time downloading. Later runs start
from cache and are much quicker.

When you are done, run the notebook's last cell — it stops the container and
frees the GPU. Run one demo at a time, so each has the whole card available.

---

## Optional: a Hugging Face account

Some models — Llama, Gemma and a few others — require you to accept their
licence before you can download them. If a demo reports an authentication or
"gated repository" error:

1. Create a free account at <https://huggingface.co>.
2. Open the model's page (the notebook prints the exact model id) and accept the
   licence.
3. Create a read token at <https://huggingface.co/settings/tokens>.
4. Either log in once in a terminal:

   ```bash
   pip install -U "huggingface_hub[cli]"
   hf auth login
   ```

   or paste the token into the notebook's token box in its first step. The box
   is a password field — the token is never printed or saved into the notebook.

You can avoid this entirely by choosing one of the Apache-2.0 models offered in
the same dropdown, which need no account.

## Behind a proxy

Export your proxy variables before starting JupyterLab, so both the notebook and
the containers it starts inherit them:

```bash
export http_proxy="http://proxy.example.com:port"
export https_proxy="http://proxy.example.com:port"
export no_proxy="localhost,127.0.0.1"
jupyter lab
```

## Working on a remote machine

The GPU machine does not need a desktop. Two common approaches:

**Port forwarding over SSH** — run JupyterLab on the GPU machine:

```bash
jupyter lab --no-browser --port 8888
```

and on your laptop:

```bash
ssh -L 8888:localhost:8888 <user>@<gpu-machine>
```

Then open the printed `http://localhost:8888/...` link locally.

**VS Code Remote-SSH** — connect to the GPU machine, install the Jupyter
extension, open a notebook and pick the kernel. Everything runs remotely.

Each demo also offers a shareable public link for its app, so you can hand a
colleague a URL without giving them access to the machine. The link expires when
you stop the cell.

---

Something not working? [docs/TROUBLESHOOTING.md](TROUBLESHOOTING.md) covers the
problems people actually hit.
