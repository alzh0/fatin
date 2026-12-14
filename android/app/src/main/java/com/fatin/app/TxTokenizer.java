package com.fatin.app;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.regex.Pattern;

/**
 * SentencePiece-style Unigram tokenizer for the on-device context model.
 * Matches model/tx/tokenizer.json (HF tokenizers) exactly:
 *   NFKC, drop invisible marks/tatweel/diacritics, whitespace runs -> " ", trim, then "▁" word marks (prepend always, split),
 *   Viterbi over the vocabulary scores, unknown characters -> <unk> (consecutive ones fused),
 *   then <s> ... </s>, at most MAX_LEN ids.
 * Plain Java (no Android classes) so tests can run it with javac.
 */
public final class TxTokenizer {
    public static final int MAX_LEN = 128;
    static final int BOS = 0, EOS = 2, UNK = 3;
    private static final char MARK = '▁';
    private static final Pattern WS = Pattern.compile("[\\s\\u001C-\\u001F\\u0085\\u00A0\\u1680\\u2000-\\u200A\\u2028\\u2029\\u202F\\u205F\\u3000]+");  // Android regex has no Unicode-class flag; same set as Python \s
    private static final Pattern INVISIBLE = Pattern.compile("[\\u00AD\\u0640\\u064B-\\u065F\\u0670\\u200B-\\u200F\\u202A-\\u202E\\u2060-\\u206F\\uFEFF]");

    private final HashMap<String, Integer> ids = new HashMap<>();
    private final float[] scores;
    private final int maxPieceLen;
    private final float unkScore;

    public TxTokenizer(InputStream vocab) throws IOException {
        BufferedReader r = new BufferedReader(new InputStreamReader(vocab, StandardCharsets.UTF_8));
        List<Float> sc = new ArrayList<>();
        String line;
        int maxLen = 1;
        float min = 0f;
        while ((line = r.readLine()) != null) {
            int tab = line.lastIndexOf('\t');
            String piece = line.substring(0, tab);
            float s = Float.parseFloat(line.substring(tab + 1));
            int id = sc.size();
            sc.add(s);
            if (id > UNK) {               // specials are never matched inside text
                ids.put(piece, id);
                maxLen = Math.max(maxLen, piece.length());
                min = Math.min(min, s);
            }
        }
        scores = new float[sc.size()];
        for (int i = 0; i < scores.length; i++) scores[i] = sc.get(i);
        maxPieceLen = maxLen;
        unkScore = min - 10f;             // same penalty as HF tokenizers' Unigram
    }

    public int vocabSize() { return scores.length; }

    static String normalize(String text) {
        String t = Normalizer.normalize(text, Normalizer.Form.NFKC);
        t = INVISIBLE.matcher(t).replaceAll("");
        t = WS.matcher(t).replaceAll(" ");
        int a = 0, b = t.length();
        while (a < b && t.charAt(a) == ' ') a++;
        while (b > a && t.charAt(b - 1) == ' ') b--;
        return t.substring(a, b);
    }

    public int[] encode(String text) {
        String t = normalize(text);
        List<Integer> out = new ArrayList<>();
        out.add(BOS);
        if (!t.isEmpty()) {
            String marked = MARK + t.replace(' ', MARK);
            // split before every mark, each word keeps its leading mark
            int start = 0;
            for (int i = 1; i <= marked.length(); i++) {
                if (i == marked.length() || marked.charAt(i) == MARK) {
                    viterbi(marked.substring(start, i), out);
                    start = i;
                    if (out.size() >= MAX_LEN - 1) break;
                }
            }
        }
        while (out.size() > MAX_LEN - 1) out.remove(out.size() - 1);
        out.add(EOS);
        int[] a = new int[out.size()];
        for (int i = 0; i < a.length; i++) a[i] = out.get(i);
        return a;
    }

    /** Best segmentation of one word by total score; works on code points so emoji stay whole. */
    private void viterbi(String word, List<Integer> out) {
        int[] cps = word.codePoints().toArray();
        int n = cps.length;
        // char offsets of each code point
        int[] off = new int[n + 1];
        for (int i = 0; i < n; i++) off[i + 1] = off[i] + Character.charCount(cps[i]);
        double[] best = new double[n + 1];
        int[] from = new int[n + 1];
        int[] tok = new int[n + 1];
        java.util.Arrays.fill(best, Double.NEGATIVE_INFINITY);
        best[0] = 0;
        for (int i = 0; i < n; i++) {
            if (best[i] == Double.NEGATIVE_INFINITY) continue;
            boolean single = false;
            for (int j = i + 1; j <= n && off[j] - off[i] <= maxPieceLen; j++) {
                Integer id = ids.get(word.substring(off[i], off[j]));
                if (id == null) continue;
                if (j == i + 1) single = true;
                double s = best[i] + scores[id];
                if (s > best[j]) { best[j] = s; from[j] = i; tok[j] = id; }
            }
            if (!single) {
                double s = best[i] + unkScore;
                if (s > best[i + 1]) { best[i + 1] = s; from[i + 1] = i; tok[i + 1] = UNK; }
            }
        }
        int wordStart = out.size();
        List<Integer> rev = new ArrayList<>();
        for (int j = n; j > 0; j = from[j]) rev.add(tok[j]);
        for (int k = rev.size() - 1; k >= 0; k--) {
            int id = rev.get(k);
            if (id == UNK && out.size() > wordStart && out.get(out.size() - 1) == UNK) continue; // fuse unknowns
            out.add(id);
        }
    }
}
