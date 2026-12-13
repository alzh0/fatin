import com.fatin.app.TxTokenizer;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;

/** Reads a JSON array of strings? Simpler: one message per line (\n escaped as \\n) on stdin, prints ids per line. */
public class TokParity {
    public static void main(String[] a) throws Exception {
        TxTokenizer t = new TxTokenizer(new FileInputStream(a[0]));
        BufferedReader r = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8));
        PrintStream o = new PrintStream(new FileOutputStream(FileDescriptor.out), true, "UTF-8");
        String line;
        while ((line = r.readLine()) != null) {
            String msg = line.replace("\\n", "\n").replace("\\t", "\t");
            int[] ids = t.encode(msg);
            StringBuilder sb = new StringBuilder();
            for (int i = 0; i < ids.length; i++) { if (i > 0) sb.append(' '); sb.append(ids[i]); }
            o.println(sb);
        }
    }
}
