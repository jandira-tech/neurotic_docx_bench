// docx4j 17.3.7 (docx4j-JAXB-ReferenceImpl + docx4j-export-fo, i.e. XSL-FO through Apache FOP) converting
// set convert_1000: for each row, WordprocessingMLPackage.load(file) then Docx4J.toPDF(pkg, out) -- the
// project's documented PDF export, defaults (its default font mapper, the system's fonts).
// Usage: java -cp ... Lane <list.tsv: stem TAB docx> <pdf dir> <run dir>. One long-lived JVM; a document over
// 300 s is abandoned (its thread left to die) and counted failed. Writes generate_failures.json and
// generate_timings.json into <run dir>.
import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;
import org.docx4j.Docx4J;
import org.docx4j.openpackaging.packages.WordprocessingMLPackage;

public class Lane {
  static String esc(String s) {
    StringBuilder b = new StringBuilder();
    for (char c : s.toCharArray()) {
      if (c == '"' || c == '\\') b.append('\\').append(c);
      else if (c < 0x20) b.append(String.format("\\u%04x", (int) c));
      else b.append(c);
    }
    return b.toString();
  }
  public static void main(String[] a) throws Exception {
    List<String> rows = Files.readAllLines(Path.of(a[0]));
    Path pdfDir = Path.of(a[1]), run = Path.of(a[2]);
    Files.createDirectories(pdfDir);
    StringBuilder fail = new StringBuilder("["); StringBuilder tim = new StringBuilder("{");
    int nf = 0, nt = 0, i = 0;
    for (String row : rows) {
      i++;
      String[] p = row.split("\t");
      Path dest = pdfDir.resolve(p[0] + ".pdf");
      if (Files.exists(dest)) continue;
      Path tmp = pdfDir.resolve(p[0] + ".pdf.tmp");
      ExecutorService ex = Executors.newSingleThreadExecutor(r -> { Thread t = new Thread(r); t.setDaemon(true); return t; });
      long t0 = System.nanoTime();
      String err = null;
      try {
        ex.submit(() -> {
          WordprocessingMLPackage pkg = WordprocessingMLPackage.load(new File(p[1]));
          try (OutputStream os = new FileOutputStream(tmp.toFile())) { Docx4J.toPDF(pkg, os); }
          return null;
        }).get(300, TimeUnit.SECONDS);
        if (Files.size(tmp) == 0) err = "empty PDF";
      } catch (TimeoutException e) { err = "timeout after 300 s";
      } catch (ExecutionException e) { Throwable c = e.getCause(); err = c.getClass().getName() + ": " + c.getMessage();
      } catch (Throwable e) { err = e.getClass().getName() + ": " + e.getMessage(); }
      ex.shutdownNow();
      double s = (System.nanoTime() - t0) / 1e9;
      if (err == null) {
        Files.move(tmp, dest, StandardCopyOption.REPLACE_EXISTING);
        tim.append(nt++ == 0 ? "" : ",").append("\"").append(esc(p[0])).append("\":").append(s);
      } else {
        try { Files.deleteIfExists(tmp); } catch (IOException ignored) {}
        if (err.length() > 600) err = err.substring(0, 600);
        fail.append(nf++ == 0 ? "" : ",").append("\n {\"doc\":\"").append(esc(p[0])).append("\",\"stage\":\"generate\",\"error\":\"").append(esc(err)).append("\"}");
      }
      if (i % 50 == 0) System.out.println(i + "/" + rows.size() + ", " + nf + " failed");
    }
    Files.writeString(run.resolve("generate_failures.json"), fail.append("\n]").toString());
    Files.writeString(run.resolve("generate_timings.json"), tim.append("}").toString());
    System.out.println("[docx4j-17.3.7] " + (rows.size() - nf) + " of " + rows.size() + " written, " + nf + " failed");
    System.exit(0);
  }
}
