# Gist Downloader

Disclaimer: Claude wrote this, but its made downloading and looking at my Gists much easier. I also discovered https://gisto.org/ which is also good, except there are no export or backup features.

## Install

1. Clone this repo
1. Install [uv](https://github.com/astral-sh/uv)
1. Run `uv sync`
1. Run `cp .env.example .env`
1. Get a Personal Access Token (PAT) from Github, make sure to give it the scope `gist` 
1. Populate the `.env` file with your Personal Access Token (PAT)
1. Run the command!
    ```sh
    source .env && uv run python github_gists_fetcher.py --create-readme --summary
    ```
