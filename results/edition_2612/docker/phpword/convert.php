<?php
// PHPWord 1.4.0, the DOCX -> PDF path of its docs (docs/usage/writers.md, "PDF"): set the renderer, load, write.
//   php /app/convert.php <dompdf|mpdf|tcpdf> <in.docx> <out.pdf>
// Settings::setPdfRenderer(name, path) then IOFactory::load($in) (Word2007 reader) and
// IOFactory::createWriter($phpWord, 'PDF')->save($out). Renderer options left at PHPWord's defaults.
require '/app/vendor/autoload.php';

use PhpOffice\PhpWord\IOFactory;
use PhpOffice\PhpWord\Settings;

[$_, $renderer, $in, $out] = $argv;
$map = [
    'dompdf' => [Settings::PDF_RENDERER_DOMPDF, '/app/vendor/dompdf/dompdf'],
    'mpdf' => [Settings::PDF_RENDERER_MPDF, '/app/vendor/mpdf/mpdf'],
    'tcpdf' => [Settings::PDF_RENDERER_TCPDF, '/app/vendor/tecnickcom/tcpdf'],
];
[$name, $path] = $map[$renderer];
Settings::setPdfRenderer($name, $path);
$phpWord = IOFactory::load($in);
IOFactory::createWriter($phpWord, 'PDF')->save($out);
