package com.fatin.app;

import ai.onnxruntime.OnnxTensor;
import ai.onnxruntime.OrtEnvironment;
import ai.onnxruntime.OrtSession;

import java.io.InputStream;
import java.nio.LongBuffer;
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

/**
 * The on-device context model: a small multilingual transformer (int8 ONNX, see model/train_tx.py)
 * that reads the whole message and returns the probability that it is a scam.
 * Runs with ONNX Runtime on the CPU, fully offline. No Android classes, so tests can run it.
 */
public final class TxModel implements AutoCloseable {
    private final OrtEnvironment env;
    private final OrtSession session;
    private final TxTokenizer tokenizer;

    public TxModel(byte[] onnx, InputStream vocab) throws Exception {
        tokenizer = new TxTokenizer(vocab);
        env = OrtEnvironment.getEnvironment();
        OrtSession.SessionOptions opts = new OrtSession.SessionOptions();
        opts.setIntraOpNumThreads(2);
        opts.setOptimizationLevel(OrtSession.SessionOptions.OptLevel.ALL_OPT);
        session = env.createSession(onnx, opts);
    }

    /** Probability (0..1) that the message is a scam. */
    public synchronized float prob(String text) throws Exception {
        int[] ids = tokenizer.encode(text == null ? "" : text);
        long[] in = new long[ids.length], mask = new long[ids.length];
        for (int i = 0; i < ids.length; i++) { in[i] = ids[i]; mask[i] = 1; }
        long[] shape = {1, ids.length};
        try (OnnxTensor a = OnnxTensor.createTensor(env, LongBuffer.wrap(in), shape);
             OnnxTensor b = OnnxTensor.createTensor(env, LongBuffer.wrap(mask), shape)) {
            Map<String, OnnxTensor> feed = new HashMap<>();
            feed.put("input_ids", a);
            feed.put("attention_mask", b);
            try (OrtSession.Result r = session.run(feed, Collections.singleton("logits"))) {
                float[] l = ((float[][]) r.get(0).getValue())[0];
                double m = Math.max(l[0], l[1]);
                double e0 = Math.exp(l[0] - m), e1 = Math.exp(l[1] - m);
                return (float) (e1 / (e0 + e1));
            }
        }
    }

    @Override public void close() throws Exception { session.close(); }
}
