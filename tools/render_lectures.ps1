# Local review only. Exports every slide including hidden slides. Never ship this output.
param([Parameter(Mandatory)][string]$Folder,[Parameter(Mandatory)][string]$Output)
$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$Output=(Resolve-Path -LiteralPath $Output).Path
if ($Output.StartsWith($root,[StringComparison]::OrdinalIgnoreCase)) {throw 'Use an empty temporary folder outside the repository'}
if (Get-ChildItem -LiteralPath $Output -Force) {throw 'Use an empty output folder'}
$names=[regex]::Matches([IO.File]::ReadAllText((Join-Path $root 'docs/COVERAGE.md')),'(?m)^([\w.-]+\.pptx) \S+ (\d+) \S+ \S+ (\d+)')
$numbers='00 01 02 03 04 05 06 07 08 09 11'.Split(' ')
if($names.Count -ne $numbers.Count){throw 'Deck list mismatch'}
$ppt=New-Object -ComObject PowerPoint.Application
try {
    for ($i=0;$i -lt $names.Count;$i++){
        $no=$numbers[$i]
        $source=@(Get-ChildItem -LiteralPath $Folder -Recurse -File -Filter $names[$i].Groups[1].Value)
        if ($source.Count -ne 1){throw "Missing or ambiguous deck $no"}
        $target=Join-Path $Output $no
        if (!(Test-Path -LiteralPath $target)){[void](New-Item -ItemType Directory -Path $target)}
        # Open an untitled, invisible read-only copy. Do not close the user's windows.
        $deck=$ppt.Presentations.Open($source[0].FullName,-1,-1,0)
        try {
            $count=$deck.Slides.Count
            if ($count -ne [int]$names[$i].Groups[3].Value){throw "Unexpected count for $no"}
            $h=[int](1440*$deck.PageSetup.SlideHeight/$deck.PageSetup.SlideWidth)
            $shown=0
            for ($n=1;$n -le $count;$n++){
                $slide=$deck.Slides.Item($n)
                if (!$slide.SlideShowTransition.Hidden){$shown++}
                $file=Join-Path $target ('{0:000}.png' -f $n)
                $slide.Export($file,'PNG',1440,$h)
                if (!(Test-Path -LiteralPath $file)){throw "No output for $no/$n"}
            }
            if($shown -ne [int]$names[$i].Groups[2].Value){throw "Unexpected visibility for $no"}
            Write-Output "$no $count slides ($shown visible) 1440x$h"
        } finally { $deck.Close() }
    }
} finally { [void][Runtime.InteropServices.Marshal]::ReleaseComObject($ppt) }
