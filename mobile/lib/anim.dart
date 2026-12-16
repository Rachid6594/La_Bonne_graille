import 'dart:math';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'theme.dart';

bool animationsReduites(BuildContext context) =>
    MediaQuery.disableAnimationsOf(context);

void petitChoc() => HapticFeedback.selectionClick();
void grosChoc() => HapticFeedback.mediumImpact();

/// Rétrécit un peu sous le doigt, puis revient.
class Appui extends StatefulWidget {
  const Appui({super.key, required this.child, this.onTap, this.onDoubleTap});

  final Widget child;
  final VoidCallback? onTap;
  final VoidCallback? onDoubleTap;

  @override
  State<Appui> createState() => _AppuiState();
}

class _AppuiState extends State<Appui> {
  bool _bas = false;

  void _mettre(bool v) => setState(() => _bas = v);

  @override
  Widget build(BuildContext context) => Semantics(
    button: widget.onTap != null,
    child: GestureDetector(
      behavior: HitTestBehavior.opaque,
      onTap: widget.onTap,
      onDoubleTap: widget.onDoubleTap,
      onTapDown: (_) => _mettre(true),
      onTapUp: (_) => _mettre(false),
      onTapCancel: () => _mettre(false),
      child: AnimatedScale(
        scale: _bas ? .95 : 1,
        duration: const Duration(milliseconds: 110),
        curve: Curves.easeOut,
        child: widget.child,
      ),
    ),
  );
}

/// Un nombre qui monte jusqu'à sa valeur.
class Compteur extends StatelessWidget {
  const Compteur(this.valeur, {super.key, required this.style});

  final int valeur;
  final TextStyle style;

  @override
  Widget build(BuildContext context) => TweenAnimationBuilder<double>(
    tween: Tween(begin: 0, end: valeur.toDouble()),
    duration: animationsReduites(context)
        ? Duration.zero
        : const Duration(milliseconds: 700),
    curve: Curves.easeOutCubic,
    builder: (_, v, _) => Text('${v.round()}', style: style),
  );
}

/// Arrive en grossissant, avec un petit rebond.
class Surgit extends StatelessWidget {
  const Surgit({super.key, required this.child, this.delai = 0});

  final Widget child;

  /// En millisecondes.
  final int delai;

  @override
  Widget build(BuildContext context) {
    if (animationsReduites(context)) return child;
    final total = delai + 520;
    return TweenAnimationBuilder<double>(
      tween: Tween(begin: 0, end: 1),
      duration: Duration(milliseconds: total),
      curve: Interval(delai / total, 1, curve: Curves.easeOutBack),
      builder: (_, v, enfant) => Opacity(
        opacity: v.clamp(0, 1).toDouble(),
        child: Transform.scale(scale: max(0, v), child: enfant),
      ),
      child: child,
    );
  }
}

/// Halo qui bat trois fois autour d'un coin en plein feu, puis s'arrête.
class Halo extends StatefulWidget {
  const Halo({super.key, required this.child, required this.actif});

  final Widget child;
  final bool actif;

  @override
  State<Halo> createState() => _HaloState();
}

class _HaloState extends State<Halo> with SingleTickerProviderStateMixin {
  late final _c = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 4200),
  );

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (widget.actif && _c.value == 0 && !animationsReduites(context)) {
      _c.forward();
    }
  }

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => AnimatedBuilder(
    animation: _c,
    builder: (_, enfant) {
      final t = _c.isAnimating ? (_c.value * 3) % 1 : 1.0;
      return DecoratedBox(
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(14),
          boxShadow: [
            if (t < 1)
              BoxShadow(
                color: Couleurs.braise.withValues(alpha: .7 * (1 - t)),
                spreadRadius: 14 * t,
              ),
          ],
        ),
        child: enfant,
      );
    },
    child: widget.child,
  );
}

/// Pluie de confettis jouée une fois.
class Confettis extends StatefulWidget {
  const Confettis({super.key});

  @override
  State<Confettis> createState() => _ConfettisState();
}

class _ConfettisState extends State<Confettis>
    with SingleTickerProviderStateMixin {
  late final _c = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 2600),
  )..forward();
  final _hasard = Random();
  late final _graines = [
    for (var i = 0; i < 70; i++)
      [for (var k = 0; k < 5; k++) _hasard.nextDouble()],
  ];

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => animationsReduites(context)
      ? const SizedBox.shrink()
      : IgnorePointer(
          child: CustomPaint(
            size: Size.infinite,
            painter: _PeintreConfettis(_c, _graines),
          ),
        );
}

class _PeintreConfettis extends CustomPainter {
  _PeintreConfettis(this.avance, this.graines) : super(repaint: avance);

  final Animation<double> avance;
  final List<List<double>> graines;

  static const _tons = [
    Couleurs.citron,
    Couleurs.jaune,
    Couleurs.braise,
    Colors.white,
    Couleurs.lavande,
  ];

  @override
  void paint(Canvas canvas, Size size) {
    final t = avance.value;
    if (t >= 1) return;
    for (final (i, g) in graines.indexed) {
      final angle = -pi / 2 + (g[0] - .5) * 2.4;
      final force = size.height * (.5 + g[1] * .75);
      final x = size.width / 2 + cos(angle) * force * t;
      final y =
          size.height * .42 +
          sin(angle) * force * t +
          size.height * 1.1 * t * t;
      canvas
        ..save()
        ..translate(x, y)
        ..rotate(g[2] * 6 + t * 9 * (g[3] - .5))
        ..drawRRect(
          RRect.fromRectAndRadius(
            Rect.fromCenter(
              center: Offset.zero,
              width: 6 + g[4] * 6,
              height: 10 + g[3] * 5,
            ),
            const Radius.circular(2),
          ),
          Paint()
            ..color = _tons[i % _tons.length].withValues(
              alpha: t > .75 ? (1 - t) * 4 : 1,
            ),
        )
        ..restore();
    }
  }

  @override
  bool shouldRepaint(_PeintreConfettis old) => false;
}
