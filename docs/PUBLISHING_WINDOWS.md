# Signing and publishing Alisha Read Aloud for Windows

## Why Windows blocks Alisha today

Windows **Smart App Control** runs a program file only if Microsoft's cloud service already knows
that exact file as safe, or if it carries a valid signature from a publicly trusted code-signing
certificate. Every build of `Alisha_Read_Aloud.exe` and `AlishaOfficeAddin.dll` is a new file, so
unsigned builds are blocked. The Code Integrity log shows it as:

> Code Integrity determined that a process (...\WINWORD.EXE) attempted to load
> ...\AlishaOfficeAddin.dll that did not meet the Enterprise signing level

That is why the **Alisha Read Aloud** ribbon group and right-click entry don't appear in Word on a
PC with Smart App Control on: Word is not allowed to load the unsigned add-in.

Alisha stays free and open source: signing only proves who published the files. It is done with
**Azure Artifact Signing** in your own name, the same account that signs DocuVoice.

## What the build does

`.github/workflows/windows-build.yml` runs on GitHub's Windows machines:

| Trigger | Result |
|---|---|
| Push to `main`, pull request | Tests, then an **unsigned** build as a downloadable artifact |
| Tag `v*` (for example `v0.2.1`) | The same build, **signed**, plus `SHA256SUMS.txt` and a **draft** GitHub Release |

On a tag it signs, in order:
1. `Alisha_Read_Aloud.exe`, `AlishaOfficeAddin.dll` and every other `.exe`, `.dll` or `.pyd` in the
   app folder that isn't already signed by its own publisher.
2. The installer, `Alisha-Read-Aloud-Setup-<version>.exe`, built around the signed app.

It fails if any of those files is not validly signed. Signing is skipped (not failed) until the
variables below exist.

## One-time setup (you)

### If your Azure signing account is already working for DocuVoice

You reuse the same signing account, certificate profile and app registration. Only GitHub and the
app registration need to learn about this repository:

1. **Trust this repository in Azure.** Portal → *Microsoft Entra ID* → *App registrations* → your
   signing app (the one made for DocuVoice) → *Certificates & secrets* → *Federated credentials* →
   **Add credential** → **GitHub Actions deploying Azure resources**:
   organisation `Vats-Ankur`, repository `Alisha-Read-Aloud`, entity type **Environment**,
   environment name `release`.
2. **Create the `release` environment.** GitHub → this repository → *Settings* → *Environments* →
   **New environment** → `release`. Add yourself as a required reviewer if you want to approve each
   signed release.
3. **Add the variables.** GitHub → *Settings* → *Secrets and variables* → *Actions* → **Variables**,
   with the same values DocuVoice uses:

   | Variable | Value |
   |---|---|
   | `AZURE_CLIENT_ID` | Application (client) ID of the signing app |
   | `AZURE_TENANT_ID` | Directory (tenant) ID |
   | `AZURE_SUBSCRIPTION_ID` | Your subscription ID |
   | `AZURE_SIGNING_ENDPOINT` | Signing account endpoint, with the trailing slash (East US: `https://eus.codesigning.azure.net/`) |
   | `AZURE_SIGNING_ACCOUNT` | Signing account name |
   | `AZURE_SIGNING_PROFILE` | Certificate profile name |

   These are identifiers, not passwords. No secret is stored in GitHub.

Nothing else changes in Azure: the app registration already has the
**Artifact Signing Certificate Profile Signer** role on the signing account.

### If the Azure signing account isn't set up yet

Follow *Step B* of DocuVoice's `docs/PUBLISHING_WINDOWS.md` (Azure account, `Microsoft.CodeSigning`
provider, signing account, identity validation, Public Trust certificate profile, app registration
with the signer role). The identity check takes 1–30 business days. One account and one monthly
plan signs both apps. Then do the three steps above.

## Making a signed release

```powershell
git tag v0.2.1
git push origin v0.2.1
```

Approve the run in *Actions* if the `release` environment asks for it. When it finishes, the draft
release under *Releases* holds:

| File | What it is |
|---|---|
| `Alisha-Read-Aloud-Setup-<version>.exe` | Signed installer (per-user, no admin rights) |
| `Alisha-Read-Aloud-portable.zip` | The signed app folder |
| `AlishaOfficeAddin.dll` | The signed Word/Outlook add-in on its own |
| `alisha-extension-*.zip` | Browser extensions (Chromium and Firefox) |
| `SHA256SUMS.txt` | Checksums of all of the above |

Check a download with `Get-AuthenticodeSignature .\Alisha-Read-Aloud-Setup-0.2.1.exe`: it should
say `Valid` and show your name. Publish the draft when you're happy with it.

## Using the signed add-in on the development PC

Until you install a signed release, register the signed DLL from the release instead of the local
unsigned build:

```powershell
powershell -ExecutionPolicy Bypass -File tools\register_windows.ps1 -AddinDll "C:\path\to\signed\AlishaOfficeAddin.dll"
```

Restart Word and Outlook. If Word marked the add-in as failed, re-enable it under
*File → Options → Add-ins → Manage: COM Add-ins → Go*.

## Notes

- Azure's certificates last a few days; every signature is timestamped, so signed files stay valid
  after the certificate expires.
- SmartScreen ("Windows protected your PC") may still warn about a new publisher for a while; that
  fades as people download the signed files.
- Attestations (provenance) are added only once the repository is public: GitHub offers them for
  private repositories only on Enterprise plans.
