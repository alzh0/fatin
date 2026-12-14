import com.fatin.app.FatinEngine;
import com.fatin.app.MiniJson;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.List;

/** Reads a JSON array of messages on stdin; prints one line per message:
 *  score|verdict|prob|rule_id=match1|match2;... */
public class Parity {
    public static void main(String[] a) throws Exception {
        String rules = new String(Files.readAllBytes(Paths.get(a[0])), StandardCharsets.UTF_8);
        String model = new String(Files.readAllBytes(Paths.get(a[1])), StandardCharsets.UTF_8);
        FatinEngine e = new FatinEngine(rules, model);
        String in = new String(System.in.readAllBytes(), StandardCharsets.UTF_8);
        StringBuilder out = new StringBuilder();
        for (Object o : (List<Object>) MiniJson.parse(in)) {
            FatinEngine.Result r = e.analyze((String) o);
            out.append(r.score).append('\t').append(r.verdict).append('\t').append(String.format(java.util.Locale.ROOT, "%.6f", r.prob)).append('\t');
            java.util.List<String> parts = new java.util.ArrayList<>();
            for (FatinEngine.Hit h : r.hits) parts.add((h.ruleId + "=" + String.join("|", h.matches)).replace("\n", "\\n"));
            java.util.Collections.sort(parts);
            out.append(String.join(";;", parts)).append('\n');
        }
        System.out.print(out);
        System.out.flush();
    }
}
