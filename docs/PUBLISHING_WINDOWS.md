# Signing and publishing Read Aloud for Windows

## Why Windows blocks unsigned builds

Windows **Smart App Control** runs a program file only if Microsoft's cloud service already knows
that exact file as safe, or if it carries a valid signature from a publicly trusted code-signing
certificate. Every build of `Read_Aloud.exe` and `ReadAloudOfficeAddin.dll` is a new file, so
unsigned builds are blocked. For the add-in, the Code Integrity log says:

> Code Integrity determined that a process (...\WINWORD.EXE) attempted to load
> ...\ReadAloudOfficeAddin.dll that did not meet the Enterprise signing level

That is why the **Read Aloud** ribbon group doesn't appear in Word on a PC with Smart App
Control on.

## How releases are signed

Releases are signed through **[SignPath](https://about.signpath.io)**, free for open-source
projects, with a certificate issued to **SignPath Foundation**. Windows shows "SignPath Foundation"
as the verified publisher; the installer, the file details (*Properties > Details*), *Installed apps*
and the app itself show **Ankur Vats** as the publisher and author. This works from any country.

`.github/workflows/windows-build.yml`:

| Trigger | Result |
|---|---|
| Push to `main`, pull request | Tests, then an **unsigned** build as a downloadable artifact |
| Tag `v*` (for example `v0.2.3`) | The same build, **signed**, plus `SHA256SUMS.txt`, a build-provenance attestation and a **draft** GitHub Release |

On a tag it asks SignPath to sign twice. You approve each request in SignPath (you get an email):

1. **`app`**: `Read_Aloud.exe` and `ReadAloudOfficeAddin.dll`.
2. **`installer`**: `Read-Aloud-Setup-<version>.exe`, built around the signed files.

The build waits up to an hour for each approval, then checks that all three files are validly
signed. SignPath Foundation signs only files built from this repository, so the bundled third-party
libraries (Python, Qt, numpy, ONNX Runtime and so on) keep their own publishers' signatures, or
none. Those files are the same as in many other apps, so Windows usually knows them already.

Signing is skipped (not failed) until the `SIGNPATH_ORGANIZATION_ID` variable exists.

## One-time setup (you)

SignPath Foundation's conditions ([signpath.org/terms](https://signpath.org/terms)) that matter here:
open-source licence (GPL-3.0: yes), the software is already released, multi-factor sign-in on GitHub
and SignPath, a *Code signing policy* section on the project page (the README has it), a privacy
statement ([PRIVACY.md](../PRIVACY.md)), and a manual approval for every release.

1. **Turn on two-factor authentication** on your GitHub account, if it isn't on already
   (*Settings > Password and authentication*).
2. **Make the repository public** (*Settings > General > Danger Zone > Change visibility*).
   SignPath Foundation signs open-source projects whose source anyone can check against the build.
   The `v0.2.1` preview release becomes visible at the same time; it is the "already released" version.
3. **Apply** at [signpath.org/apply](https://signpath.org/apply) with:
   - Project name: `Read Aloud`
   - Repository: `https://github.com/Vats-Ankur/Read-Aloud`
   - Licence: GPL-3.0
   - Code signing policy: `https://github.com/Vats-Ankur/Read-Aloud#code-signing-policy`
   - Privacy policy: `https://github.com/Vats-Ankur/Read-Aloud/blob/main/PRIVACY.md`
   - Build system: GitHub Actions (GitHub-hosted runners)
   - Files to sign: `Read_Aloud.exe`, `ReadAloudOfficeAddin.dll`, the Inno Setup installer

   SignPath reviews the project by hand; it can take a few weeks.
4. **When approved, in SignPath** (app.signpath.io, signed in with two-factor authentication):
   1. Open the project and note its **slug** (if it isn't `Read-Aloud`, add a GitHub
      variable `SIGNPATH_PROJECT_SLUG` with the real one).
   2. *Trusted build systems*: make sure **GitHub.com** is linked to the project.
   3. *Artifact configurations*: create **`app`** and **`installer`**, pasting
      [`.signpath/artifact-configurations/app.xml`](../.signpath/artifact-configurations/app.xml) and
      [`installer.xml`](../.signpath/artifact-configurations/installer.xml). They only accept files
      whose product name is *Read Aloud* and whose version matches the release.
   4. *Signing policies*: the release policy is usually **`release-signing`** (if not, add a GitHub
      variable `SIGNPATH_POLICY_SLUG`). Make yourself **approver**, and make the user whose API token
      the build uses a **submitter**.
   5. *API token*: SignPath > your user (or a dedicated CI user) > **API token** > create. Copy it.
   6. *Organization ID*: SignPath > *Settings*; copy the organization ID.
5. **In GitHub** (this repository):
   1. *Settings > Environments* > **New environment** `release`. Add yourself as a required
      reviewer if you also want to approve the run before it starts.
   2. In that environment: **Add environment secret** `SIGNPATH_API_TOKEN` = the token from 4.5.
   3. *Settings > Secrets and variables > Actions > Variables* > **New repository variable**
      `SIGNPATH_ORGANIZATION_ID` = the ID from 4.6.

## Making a signed release

`v0.2.1` and `v0.2.2` are unsigned previews, so the first signed release is `v0.2.3` at the earliest.

1. Set the version in **`read_aloud/__init__.py`** (`__version__ = "0.2.3"`). The exe and add-in file
   details, the installer and the browser extension read it from there, and the build fails if the
   tag and this version differ. Also update the fallback `AppVersion` in `installer/read_aloud.iss`,
   used only for local builds.
2. Write the release notes in `docs/releases/v0.2.3.md` (copy the `v0.2.2` file as a start).
3. Commit, then tag and push:

   ```powershell
   git tag -a v0.2.3 -m "Read Aloud 0.2.3"
   git push origin main v0.2.3
   ```

4. Approve the two signing requests in SignPath when the emails arrive.
5. Check the draft under *Releases*, then publish it. Check a download with
   `Get-AuthenticodeSignature .\Read-Aloud-Setup-0.2.3.exe`: it should say `Valid`.

| Release file | What it is |
|---|---|
| `Read-Aloud-Setup-<version>.exe` | Signed installer (per-user, no admin rights) |
| `Read-Aloud-portable.zip` | The app folder, with the signed exe and add-in |
| `ReadAloudOfficeAddin.dll` | The signed Word/Outlook add-in on its own |
| `read-aloud-extension-*.zip` | Browser extensions (Chromium and Firefox) |
| `SHA256SUMS.txt` | Checksums of all of the above |

## Using the signed add-in on the development PC

Until you install a signed release, register the signed DLL from the release instead of the local
unsigned build:

```powershell
powershell -ExecutionPolicy Bypass -File tools\register_windows.ps1 -AddinDll "C:\path\to\signed\ReadAloudOfficeAddin.dll"
```

Restart Word and Outlook. If Word marked the add-in as failed, re-enable it under
*File > Options > Add-ins > Manage: COM Add-ins > Go*.

## Signing another app the same way

Each new app is its own SignPath Foundation project with its own application (step 3). The rest is
a copy:

1. Public repository, OSI licence, a first (unsigned) release, two-factor authentication.
2. Put the publisher's name and the product name and version into every program file you build
   (Windows file details), from one version source.
3. Add a `## Code signing policy` section (the SignPath attribution sentence, committers,
   reviewers and approvers) and a privacy statement to the README, plus a `PRIVACY.md`.
4. Copy `.signpath/artifact-configurations/*.xml` and the signing steps of
   `.github/workflows/windows-build.yml` (upload, submit, put back: once for the program files and
   once for the installer), changing the product name and file names.
5. Apply at signpath.org, then do steps 4 and 5 above for the new project.

## Notes

- Every signature is timestamped, so signed files stay valid after SignPath's certificate expires.
- SmartScreen ("Windows protected your PC") may still warn for a while after a new release; that
  fades as people download the signed files.
- If SignPath Foundation ever stops signing the project, nothing already released stops working.
