import com.fatin.app.TxModel;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;

/** args: model.onnx vocab.txt ; stdin: one message per line (\n escaped) ; prints prob per line. */
public class TxParity {
    public static void main(String[] a) throws Exception {
        try (TxModel m = new TxModel(Files.readAllBytes(Paths.get(a[0])), new FileInputStream(a[1]))) {
            BufferedReader r = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8));
            PrintStream o = new PrintStream(new FileOutputStream(FileDescriptor.out), true, "UTF-8");
            String line;
            long t0 = System.nanoTime(); int n = 0;
            while ((line = r.readLine()) != null) { o.println(m.prob(line.replace("\\n", "\n").replace("\\t", "\t"))); n++; }
            System.err.println("avg_ms " + (System.nanoTime() - t0) / 1e6 / Math.max(1, n));
        }
    }
}
