<?php
// Windows copy of results/edition_2612/docker/phpword/convert.php: the only change is that /app becomes __DIR__
// (C:\ndbwin\tools\phpword-1.4.0), where phpword_setup.ps1 ran the Dockerfile's composer require.
// PHPWord 1.4.0, the DOCX -> PDF path of its docs (docs/usage/writers.md, "PDF"): set the renderer, load, write.
//   php /app/convert.php <dompdf|mpdf|tcpdf> <in.docx> <out.pdf>
// Settings::setPdfRenderer(name, path) then IOFactory::load($in) (Word2007 reader) and
// IOFactory::createWriter($phpWord, 'PDF')->save($out). Renderer options left at PHPWord's defaults.
require __DIR__ . '/vendor/autoload.php';

use PhpOffice\PhpWord\IOFactory;
use PhpOffice\PhpWord\Settings;

[$_, $renderer, $in, $out] = $argv;
$map = [
    'dompdf' => [Settings::PDF_RENDERER_DOMPDF, __DIR__ . '/vendor/dompdf/dompdf'],
    'mpdf' => [Settings::PDF_RENDERER_MPDF, __DIR__ . '/vendor/mpdf/mpdf'],
    'tcpdf' => [Settings::PDF_RENDERER_TCPDF, __DIR__ . '/vendor/tecnickcom/tcpdf'],
];
[$name, $path] = $map[$renderer];
Settings::setPdfRenderer($name, $path);
$phpWord = IOFactory::load($in);
IOFactory::createWriter($phpWord, 'PDF')->save($out);
