<#
.SYNOPSIS
    Signiert alle Commits des aktuellen Branches seit origin/master neu (SSH- oder GPG-Signatur).

.DESCRIPTION
    Claude committet in einer Linux-VM ohne Zugriff auf deinen Signaturschluessel. Seine Commits
    erscheinen auf GitHub deshalb als "Unverified". Dieses Skript erzeugt jeden Commit des
    Branches mit deiner ueblichen Signatur-Einstellung neu (user.signingkey, gpg.format).
    Autor und Autorendatum bleiben gleich, nur die Hashes aendern sich.

    Die Git-Hooks sind dabei abgeschaltet, sonst wuerde der post-commit-Hook bei jedem Commit
    das CHANGELOG neu schreiben.

.PARAMETER Base
    Bis wohin neu signiert wird (Standard: origin/master).

.PARAMETER Push
    Danach gleich mit --force-with-lease pushen.

.EXAMPLE
    .\scripts\sign-branch.ps1
    .\scripts\sign-branch.ps1 -Push
#>
param(
    [string]$Base = "origin/master",
    [switch]$Push
)

$ErrorActionPreference = "Stop"
Set-Location (git rev-parse --show-toplevel)

function Fail([string]$Message) {
    Write-Host $Message -ForegroundColor Red
    exit 1
}

function Count-Unsigned([string]$Range) {
    # Looks at the raw commit for a signature header; does not need gpg.ssh.allowedSignersFile.
    $missing = 0
    foreach ($sha in @(git rev-list $Range)) {
        $raw = git cat-file commit $sha
        if (-not ($raw | Select-String -Pattern '^gpgsig' -Quiet)) { $missing++ }
    }
    return $missing
}

$branch = git rev-parse --abbrev-ref HEAD
if ($branch -eq "HEAD") { Fail "Kein Branch ausgecheckt (detached HEAD)." }
if ($branch -eq "master" -or $branch -eq "main") { Fail "Auf $branch wird nicht neu signiert." }
if (git status --porcelain --untracked-files=no) {
    Fail "Es gibt ungespeicherte Aenderungen. Bitte erst committen oder stashen."
}
$signingKey = git config user.signingkey
if (-not $signingKey) { Fail "user.signingkey ist nicht gesetzt: Git weiss nicht, womit es signieren soll." }

git fetch origin --quiet
$range = "$Base..HEAD"
$count = [int](git rev-list --count $range)
if ($count -eq 0) {
    Write-Host "Keine Commits seit $Base, nichts zu tun."
    exit 0
}
if (git rev-list --merges $range) {
    Fail "Der Branch enthaelt Merge-Commits; die wuerden beim Neusignieren verloren gehen."
}
$unsigned = Count-Unsigned $range
Write-Host "$branch : $count Commits seit $Base, davon $unsigned unsigniert."
if ($unsigned -eq 0) {
    Write-Host "Alles schon signiert."
    if (-not $Push) { exit 0 }
} else {
    $noHooks = Join-Path (git rev-parse --git-dir) "keine-hooks"
    git -c "core.hooksPath=$noHooks" rebase --force-rebase --gpg-sign $Base
    if ($LASTEXITCODE -ne 0) {
        git rebase --abort 2>$null
        Fail "Neusignieren abgebrochen, der Branch ist unveraendert."
    }
    $left = Count-Unsigned $range
    if ($left -ne 0) { Fail "$left Commits sind danach immer noch unsigniert." }
    Write-Host "$count Commits neu signiert." -ForegroundColor Green
}

if ($Push) {
    git push --force-with-lease origin $branch
    if ($LASTEXITCODE -ne 0) { Fail "Push fehlgeschlagen." }
    Write-Host "Gepusht: $branch" -ForegroundColor Green
} else {
    Write-Host "Zum Hochladen: git push --force-with-lease origin $branch"
}
