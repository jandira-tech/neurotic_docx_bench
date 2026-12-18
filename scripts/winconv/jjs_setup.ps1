# jubarte-js 0.2.0 at 1b3a4614 (the commit the edition's jubarte-js lanes name) for the VM: dist/ and bin/ built on the
# Mac from a worktree at that commit (`pnpm install --frozen-lockfile && pnpm run build`, platform-neutral JS),
# copied to C:\ndbwin\jubarte-first (the drivers' ../jubarte-first), with every dependency of the same lockfile, dev ones
# included: the Mac lanes ran from a full development install, where the optional peers the PDF writer loads
# (@cantoo/pdf-lib 2.11.1, fontkit 3.0.0, pdfjs-dist 6.5.438) come from devDependencies; a --prod install has none.
$ErrorActionPreference = "Continue"; $ProgressPreference = "SilentlyContinue"
$env:PATH = "C:\ndbwin\tc\node;$env:PATH"
$S = "\\Mac\ndb\out\winword\winconv\jubarte-js-1b3a4614"; $D = "C:\ndbwin\jubarte-first"; $log = "C:\ndbwin\tc\jjs_setup.log"
Remove-Item -Recurse -Force $D -ErrorAction SilentlyContinue; New-Item -ItemType Directory -Force $D | Out-Null
Copy-Item -Recurse "$S\dist", "$S\bin" $D
Copy-Item "$S\package.json", "$S\pnpm-lock.yaml", "$S\pnpm-workspace.yaml" $D
$env:CI = "true"; $env:LEFTHOOK = "0"
Push-Location $D
npx -y pnpm@12.22.0 install --frozen-lockfile *>> "C:\ndbwin\tc\jjs_install.log"
"$(Get-Date -Format s) jubarte-js install exit $LASTEXITCODE" | Tee-Object -Append $log
node -e "import('file:///C:/ndbwin/jubarte-first/dist/node.mjs').then(m=>console.log('exports',Object.keys(m).length))" 2>&1 | Tee-Object -Append $log
Pop-Location
