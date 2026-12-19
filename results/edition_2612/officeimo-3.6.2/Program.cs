// OfficeIMO.Word.Pdf 3.6.2 (github.com/EvotecIT/OfficeIMO) converting set convert_1000, as its README shows:
//   using var document = WordDocument.Load(path); document.SaveAsPdf(pdfPath);   (defaults)
// args: <list.tsv of stem\tdocx> <pdf dir> <run dir>. One long-lived process; a document over 180 s is a
// timeout failure (left running in the background); existing PDFs are kept. Writes generate_failures.json
// and generate_timings.json into <run dir>.
using System.Text.Json;
using OfficeIMO.Word;
using OfficeIMO.Word.Pdf;

var failures = new List<Dictionary<string, string>>();
var timings = new Dictionary<string, double>();
foreach (var line in File.ReadLines(args[0])) {
    var p = line.Split('\t');
    var dest = Path.Combine(args[1], p[0] + ".pdf");
    if (File.Exists(dest)) continue;
    var tmp = dest + ".tmp.pdf";
    var sw = System.Diagnostics.Stopwatch.StartNew();
    var task = Task.Run(() => { using var document = WordDocument.Load(p[1]); document.SaveAsPdf(tmp); });
    try {
        if (!task.Wait(TimeSpan.FromSeconds(180))) { failures.Add(new() { ["doc"] = p[0], ["stage"] = "generate", ["error"] = "timeout after 180 s" }); continue; }
        if (!File.Exists(tmp) || new FileInfo(tmp).Length == 0) throw new IOException("no PDF written");
        File.Move(tmp, dest, true);
        timings[p[0]] = sw.Elapsed.TotalSeconds;
    } catch (Exception e) {
        var x = e is AggregateException a ? a.InnerException! : e;
        var msg = $"{x.GetType().Name}: {x.Message}".Replace('\n', ' ');
        failures.Add(new() { ["doc"] = p[0], ["stage"] = "generate", ["error"] = msg.Length > 600 ? msg[..600] : msg });
        File.Delete(tmp);
    }
    if ((timings.Count + failures.Count) % 100 == 0) Console.WriteLine($"{timings.Count + failures.Count} done, {failures.Count} failed");
}
File.WriteAllText(Path.Combine(args[2], "generate_failures.json"), JsonSerializer.Serialize(failures, new JsonSerializerOptions { WriteIndented = true }));
File.WriteAllText(Path.Combine(args[2], "generate_timings.json"), JsonSerializer.Serialize(timings));
Console.WriteLine($"{timings.Count} written, {failures.Count} failed");
Environment.Exit(0);
