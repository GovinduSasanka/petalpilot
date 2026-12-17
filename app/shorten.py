import onnx as o
from onnx import helper as h, TensorProto as T

m = o.load("work/asr/encoder_model_quantized.onnx")
g = m.graph
for i, n in enumerate(g.node):
    if n.name == "/Add_2":
        n.input[1] = "shortpositions"
        g.initializer.extend(
            [h.make_tensor(k, T.INT64, [1], [v]) for k, v in [("zero", 0), ("one", 1)]]
        )
        for j, node in enumerate(
            [
                h.make_node("Shape", [n.input[0]], ["lens"]),
                h.make_node("Gather", ["lens", "one"], ["frames"], axis=0),
                h.make_node(
                    "Slice",
                    ["embed_positions.weight", "zero", "frames", "zero"],
                    ["shortpositions"],
                ),
            ]
        ):
            g.node.insert(i + j, node)
        break
g.output[0].type.tensor_type.shape.dim[1].dim_param = "frames_out"
o.checker.check_model(m)
o.save(m, "work/asr/short.onnx")
