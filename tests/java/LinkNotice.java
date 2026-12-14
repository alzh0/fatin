import com.fatin.app.FatinEngine;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;

/** Reads one message per line (\n written as \\n) and prints 1 if it would get the
 *  "check this link" notice, else 0. */
public class LinkNotice {
    public static void main(String[] a) throws Exception {
        FatinEngine e = new FatinEngine(new String(Files.readAllBytes(Paths.get(a[0])), StandardCharsets.UTF_8),
                new String(Files.readAllBytes(Paths.get(a[1])), StandardCharsets.UTF_8));
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8));
        String line;
        while ((line = in.readLine()) != null) System.out.println(e.hasUncheckedLink(line.replace("\\n", "\n")) ? 1 : 0);
    }
}
