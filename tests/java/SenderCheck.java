import com.fatin.app.FatinEngine;
import com.fatin.app.MiniJson;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/** Reads a JSON array of [text, channel, sender]; prints the sorted rule ids per line. */
public class SenderCheck {
    public static void main(String[] a) throws Exception {
        String rules = new String(Files.readAllBytes(Paths.get(a[0])), StandardCharsets.UTF_8);
        String model = new String(Files.readAllBytes(Paths.get(a[1])), StandardCharsets.UTF_8);
        FatinEngine e = new FatinEngine(rules, model);
        StringBuilder out = new StringBuilder();
        for (Object o : (List<Object>) MiniJson.parse(new String(System.in.readAllBytes(), StandardCharsets.UTF_8))) {
            List<Object> c = (List<Object>) o;
            List<String> ids = new ArrayList<>();
            for (FatinEngine.Hit h : e.analyzeRules((String) c.get(0), (String) c.get(1), (String) c.get(2))) ids.add(h.ruleId);
            Collections.sort(ids);
            out.append(String.join(",", ids)).append('\n');
        }
        System.out.print(out);
    }
}
