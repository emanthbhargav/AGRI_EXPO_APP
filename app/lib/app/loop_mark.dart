import 'package:material_ui/material_ui.dart';

import '../core/theme/tokens.dart';

/// Farm Loop loop-leaf mark: a rounded deep-green tile with a three-node loop
/// and leaf accent, drawn in vector shapes (no text baked into the mark).
class LoopMark extends StatelessWidget {
  const LoopMark({super.key, this.size = 64});

  final double size;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return ExcludeSemantics(
      child: Container(
        width: size,
        height: size,
        decoration: BoxDecoration(
          color: c.primary,
          borderRadius: BorderRadius.circular(size * 0.28),
        ),
        child: CustomPaint(painter: _LoopMarkPainter(color: c.onPrimary)),
      ),
    );
  }
}

class _LoopMarkPainter extends CustomPainter {
  const _LoopMarkPainter({required this.color});

  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final s = size.width;
    final stroke = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = s * 0.065
      ..strokeCap = StrokeCap.round;
    final fill = Paint()..color = color;

    // Loop ring (open at the lower right for the leaf tail).
    final ring = Rect.fromCircle(
      center: Offset(s * 0.5, s * 0.5),
      radius: s * 0.27,
    );
    canvas.drawArc(ring, 0.55, 5.4, false, stroke);

    // Leaf shape in the centre.
    final leaf = Path()
      ..moveTo(s * 0.5, s * 0.62)
      ..cubicTo(s * 0.33, s * 0.56, s * 0.36, s * 0.36, s * 0.56, s * 0.33)
      ..cubicTo(s * 0.62, s * 0.5, s * 0.57, s * 0.58, s * 0.5, s * 0.62)
      ..close();
    canvas.drawPath(leaf, fill);

    // Three nodes: water, fish, waste.
    canvas.drawCircle(Offset(s * 0.23, s * 0.5), s * 0.055, fill);
    canvas.drawCircle(Offset(s * 0.5, s * 0.23), s * 0.055, fill);
    canvas.drawCircle(Offset(s * 0.77, s * 0.5), s * 0.055, fill);
  }

  @override
  bool shouldRepaint(covariant _LoopMarkPainter oldDelegate) =>
      oldDelegate.color != color;
}
