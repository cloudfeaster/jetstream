# Redirect sites

The redirect pack is for a repo whose only job is to send another domain to a website's domain: someone who types `example.ca`, or any page on it, ends up at the same page on `https://example.com`, with `example.com` in the address bar. The repo is a GitHub Pages site whose custom domain is `example.ca`, and it has no pages of its own: jetstream writes them from the target in `pyproject.toml`.

One redirect repo sends one domain, and its `www`, to one target. A Pages site has exactly one custom domain, so `example.ca` and `example.ai` each need a repo, such as `example-website-redirect-ca` and `example-website-redirect-ai`. A repo can't have this pack and the website pack together, since both deploy it to Pages.

In Claude Code, `/jetstream-new-repo` starts a redirect repo, with `jetstream new-repo --pack redirect --target https://example.com` ([new-repo.md](../core/new-repo.md)).

## Why a Pages site

It keeps everything on GitHub, with the domain at its registrar and no other supplier.

- **DNS alone can't redirect.** It maps a name to an address, so the browser still asks for `example.ca` and keeps it in the address bar. The address bar only changes when a server answers with a redirect, and that server needs a TLS certificate for `example.ca`.
- **The website can't take a second domain.** Adding `example.ca` to the website's Pages settings would replace `example.com`, not add to it.
- **A registrar's or DNS host's "forwarding"** is that host's own web servers sending a 301. HTTPS, and keeping the path, vary from host to host, and switching to one that does both means a new supplier. So does a cloud redirect, such as a storage bucket behind a CDN.
- **A Pages site** gets its certificate issued and renewed by GitHub, which also redirects `www` to the apex and enforces HTTPS.

The trade-off: Pages can't set a status code or a header, so it can't send a real `301 Moved Permanently`. The page sends the browser on instead:

- `index.html` and `404.html`, the same page, run `location.replace(target + location.pathname + location.search + location.hash)`. Pages serves `404.html` for every path that doesn't exist, so `example.ca/about/` goes to `example.com/about/`, and `replace` keeps the redirect page out of the browser's history, so the back button still works.
- A browser without JavaScript gets a `<meta http-equiv="refresh">` to the target's home page.
- Search engines get a `<link rel="canonical">` to the target's home page. They usually treat a JavaScript or meta refresh redirect much like a 301, though less directly.

Tools that don't run JavaScript, such as `curl`, link checkers and some bots, see a `200` and stop there. For a domain that only exists to send people to the website, that's acceptable.

## What the repo needs

`pyproject.toml` names the target, an `https://` URL with a lowercase domain and nothing after it:

```toml
[tool.jetstream]
packs = ["core", "redirect"]

[tool.jetstream.redirect]
target = "https://example.com"
```

The table has no other key, and `jetstream build-redirect` fails, naming the problem, if the target is missing or isn't in that form.

## What the pack adds

| File | What it does |
|---|---|
| a step in `jetstream lint` | on every pull request and push to `main`, writes the pages (`jetstream build-redirect`), so a pull request with a bad target can't merge |
| `.github/workflows/jetstream-redirect-deploy.yaml` | on every push to `main`, writes the pages and deploys them to GitHub Pages, once the repo's Pages source is "GitHub Actions"; until then nothing is published, and the deploy is skipped, with a notice saying why |

The pages aren't committed: the workflows write them each time, so they always match the target. To see them:

```bash
jetstream build-redirect /tmp/redirect
```

## Putting it live

An owner does these once the repo's first pull request has merged. The domain here is `example.ca`, and the org's Pages domain is `<org>.github.io`.

1. **Verify the domain for the org**, so no other account can claim it for its own Pages site: in the org's Settings → Pages, "Add a domain", add the TXT record GitHub gives (`_github-pages-challenge-<org>.example.ca`) at the domain's DNS provider, then "Verify". Leave the TXT record in place, or the domain stops being verified.
1. **Point its DNS at Pages**, at the domain's DNS provider:
    - for `example.ca`, four A records, `185.199.108.153`, `185.199.109.153`, `185.199.110.153` and `185.199.111.153`, and, for IPv6, four AAAA records, `2606:50c0:8000::153`, `2606:50c0:8001::153`, `2606:50c0:8002::153` and `2606:50c0:8003::153`;
    - for `www.example.ca`, a CNAME to `<org>.github.io`;
    - remove any other A, AAAA or CNAME records for those names (leave MX and TXT records alone), and turn off any parking or forwarding the registrar set up.

    `dig example.ca +noall +answer -t A` and `dig www.example.ca +noall +answer` show the records once they've propagated, which can take up to a day.
1. **Set up Pages**, in the repo's Settings → Pages: set the source to "GitHub Actions", and the custom domain to `example.ca`.
1. **Deploy:** run the deploy on `main` (`gh workflow run jetstream-redirect-deploy.yaml`).
1. **Enforce HTTPS** once Settings → Pages shows the certificate is issued, which can take a while after the DNS changes (`gh api -X PUT repos/<org>/<repo>/pages -F https_enforced=true`).
1. **Check it** in a browser: `https://example.ca/`, `http://www.example.ca/` and `https://example.ca/some/page/?q=1` each end up at the same path on `https://example.com`.

[GitHub's docs](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site) have the details. To stop redirecting, an owner turns Pages off (`gh api -X DELETE repos/<org>/<repo>/pages`): unpublishing the site isn't enough, because the next run on `main` publishes it again.
