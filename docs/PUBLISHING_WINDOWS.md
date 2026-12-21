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
| Tag `v*` (for example `v0.2.2`) | The same build, **signed**, plus `SHA256SUMS.txt` and a **draft** GitHub Release |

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

### If the Azure signing account isn't set up yet (Basic plan, from scratch)

One signing account on the **Basic** plan (about US$9.99 a month, 5,000 signatures, one
certificate profile; confirm on the [pricing page](https://azure.microsoft.com/pricing/details/artifact-signing/))
signs both Alisha and DocuVoice. Individuals must live in the **USA or Canada**. Billing starts
when the signing account is created (step 4), not when you first sign. The identity check takes
1–30 business days.

1. **Azure subscription.** Sign up at https://azure.microsoft.com with your personal Microsoft
   account and choose **Pay-as-you-go**. The billing account type must be **Individual**, and the
   legal name and address must match your government ID exactly: that name is what Windows shows as
   the publisher.
2. **Budget alert (recommended).** Portal → *Cost Management* → *Budgets* → **Add**: monthly,
   US$15, email alert at 80%. It warns you if anything costs more than the Basic plan.
3. **Register the provider.** Portal → *Subscriptions* → your subscription → *Resource providers* →
   search `Microsoft.CodeSigning` → **Register**. Wait until it says *Registered*.
4. **Create the signing account.** Portal → search **Artifact Signing Accounts** → **Create**:
   - Resource group: **Create new**, for example `rg-codesigning`
   - Account name: 3–24 letters and digits, for example `vatsankursigning`
   - Region: **East US** (endpoint `https://eus.codesigning.azure.net/`). Write the endpoint down.
   - Pricing tier: **Basic**
   - **Review + create** → **Create**.
5. **Give yourself the verifier role.** Signing account → *Access control (IAM)* → **Add role
   assignment** → **Artifact Signing Identity Verifier** → *Members*: yourself → **Review + assign**.
6. **Verify your identity.** Signing account → *Identity validations* → set the dropdown to
   **Individual** → **New identity** → **Public**. Fill in your legal name and address exactly as on
   your ID, then follow the emailed link: it uses the **Microsoft Authenticator** app and a photo of
   your passport, driving licence or ID card plus a selfie. Wait until the status is **Completed**.
7. **Create the certificate profile.** Signing account → *Certificate profiles* → **Create** →
   **Public Trust** → name it, for example `vatsankur-public` → select your verified identity →
   **Create**. Write the profile name down.
8. **Let GitHub sign without a password (OIDC).** Portal → *Microsoft Entra ID* → *App
   registrations* → **New registration** → name `vats-ankur-github-signing` → **Register**. Write
   down the **Application (client) ID** and **Directory (tenant) ID** from its *Overview*.
9. **Allow that app to sign.** Signing account → *Access control (IAM)* → **Add role assignment** →
   **Artifact Signing Certificate Profile Signer** → *Members*: *User, group, or service principal*
   → `vats-ankur-github-signing` → **Review + assign**.
10. **Connect each repository:** do the three steps under *If your Azure signing account is already
    working for DocuVoice* above, once for `Alisha-Read-Aloud` and once for `DocuVoice`
    (one federated credential per repository, both with environment `release`, on the same app
    registration). The subscription ID is on the portal's *Subscriptions* page.

When it's all in place, push a new version tag; the build log's *Verify signatures* step prints your
name as the certificate subject.

## Making a signed release

`v0.2.1` is published as an unsigned preview, so the first signed release is `v0.2.2`. Raise the
version first in `alisha/__init__.py`, `installer/alisha.iss`, `browser-extension/manifest.base.json`
and the add-in's `AssemblyVersion`, and add `docs/releases/v0.2.2.md` (the release notes the
workflow uses).

```powershell
git tag v0.2.2
git push origin v0.2.2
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

Check a download with `Get-AuthenticodeSignature .\Alisha-Read-Aloud-Setup-0.2.2.exe`: it should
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
