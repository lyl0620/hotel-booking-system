# Update TOC field, compact TOC line spacing, save and export PDF.
param(
    [Parameter(Mandatory = $true)][string]$Docx,
    [Parameter(Mandatory = $true)][string]$Pdf
)

$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open($Docx, $false, $false)
    if ($doc.TablesOfContents.Count -gt 0) { $doc.TablesOfContents.Item(1).Update() }
    $doc.Fields.Update() | Out-Null

    foreach ($p in $doc.Paragraphs) {
        $name = $p.Style.NameLocal
        if ($name -match '^(TOC|\u76ee\u5f55)') {
            $p.Format.LineSpacingRule = 0
            $p.Format.SpaceBefore = 0
            $p.Format.SpaceAfter = 0
        }
    }

    $doc.Repaginate()
    $doc.Save()
    $doc.ExportAsFixedFormat($Pdf, 17)
    $pages = $doc.ComputeStatistics(2)
    $doc.Close(0)
    Write-Output "OK pages=$pages"
}
finally {
    $word.Quit()
}
