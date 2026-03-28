import 'dart:ui';
import 'package:flutter/material.dart';

/// iOS 26 Liquid Glass card with multi-layer inset shadows.
///
/// Renders a frosted-glass surface whose edges look like precision-ground thick
/// glass: a bright specular highlight on the top-left bevel, a soft inner
/// shadow on the bottom-right, and a gentle outer depth shadow. The result is
/// a "liquid" / "3-D" feel that goes beyond plain glassmorphism.
class LiquidGlassCard extends StatelessWidget {
  const LiquidGlassCard({
    super.key,
    required this.child,
    this.padding,
    this.margin,
    this.borderRadius = 26,
    this.blurSigma = 18,
    this.fillOpacity,
    this.enableBlur = true,
    this.enableShadow = true,
    this.width,
  });

  final Widget child;
  final EdgeInsetsGeometry? padding;
  final EdgeInsetsGeometry? margin;
  final double borderRadius;
  final double blurSigma;
  final double? width;

  /// Base opacity for the glass fill.
  /// Defaults to 0.78 in light mode, 0.12 in dark mode.
  final double? fillOpacity;

  final bool enableBlur;
  final bool enableShadow;

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final base = fillOpacity ?? (isDark ? 0.12 : 0.78);
    final br = BorderRadius.circular(borderRadius);

    // Outer wrapper carries the drop shadows and margin.
    Widget result = Container(
      width: width,
      margin: margin,
      decoration: BoxDecoration(
        borderRadius: br,
        boxShadow: enableShadow
            ? [
                // Primary depth shadow
                BoxShadow(
                  color: const Color(0xFFB0BEC5)
                      .withValues(alpha: isDark ? 0.35 : 0.26),
                  blurRadius: 30,
                  offset: const Offset(0, 12),
                ),
                // Tight contact shadow for grounding
                BoxShadow(
                  color: const Color(0xFF9BAEC8)
                      .withValues(alpha: isDark ? 0.18 : 0.08),
                  blurRadius: 4,
                  offset: const Offset(0, 1),
                ),
              ]
            : null,
      ),
      child: ClipRRect(
        borderRadius: br,
        child: _buildInner(isDark, base, br),
      ),
    );

    return result;
  }

  Widget _buildInner(bool isDark, double base, BorderRadius br) {
    final glass = Container(
      padding: padding,
      decoration: BoxDecoration(
        borderRadius: br,
        // Specular fill: top-left brighter, bottom-right dimmer
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          stops: const [0.0, 0.5, 1.0],
          colors: isDark
              ? [
                  Colors.white
                      .withValues(alpha: (base * 1.6).clamp(0.0, 1.0)),
                  Colors.white.withValues(alpha: base),
                  Colors.white
                      .withValues(alpha: (base * 0.45).clamp(0.0, 1.0)),
                ]
              : [
                  Colors.white
                      .withValues(alpha: (base * 1.08).clamp(0.0, 1.0)),
                  Colors.white.withValues(alpha: base),
                  Colors.white
                      .withValues(alpha: (base * 0.80).clamp(0.0, 1.0)),
                ],
        ),
        // Bright rim simulating the top/left edge of polished glass
        border: Border.all(
          color: isDark
              ? Colors.white.withValues(alpha: 0.16)
              : Colors.white.withValues(alpha: 0.60),
          width: 1.4,
        ),
      ),
      child: child,
    );

    // Stack the glass fill + two inset-shadow overlays
    final layered = Stack(
      fit: StackFit.passthrough,
      children: [
        glass,
        // Inset highlight: bright top-left bevel
        Positioned.fill(
          child: IgnorePointer(
            child: DecoratedBox(
              decoration: BoxDecoration(
                borderRadius: br,
                gradient: RadialGradient(
                  center: const Alignment(-0.9, -0.9),
                  radius: 1.6,
                  colors: [
                    Colors.white.withValues(alpha: isDark ? 0.14 : 0.45),
                    Colors.white.withValues(alpha: 0.0),
                  ],
                  stops: const [0.0, 0.55],
                ),
              ),
            ),
          ),
        ),
        // Inset shadow: darker bottom-right edge
        Positioned.fill(
          child: IgnorePointer(
            child: DecoratedBox(
              decoration: BoxDecoration(
                borderRadius: br,
                gradient: RadialGradient(
                  center: const Alignment(0.95, 0.95),
                  radius: 1.4,
                  colors: [
                    const Color(0xFF8E99A8)
                        .withValues(alpha: isDark ? 0.12 : 0.09),
                    const Color(0xFF8E99A8).withValues(alpha: 0.0),
                  ],
                  stops: const [0.0, 0.5],
                ),
              ),
            ),
          ),
        ),
        // Inner edge glow along the top
        Positioned(
          top: 0,
          left: 0,
          right: 0,
          height: 6,
          child: IgnorePointer(
            child: Container(
              decoration: BoxDecoration(
                borderRadius: BorderRadius.only(
                  topLeft: Radius.circular(borderRadius),
                  topRight: Radius.circular(borderRadius),
                ),
                gradient: LinearGradient(
                  begin: Alignment.topCenter,
                  end: Alignment.bottomCenter,
                  colors: [
                    Colors.white.withValues(alpha: isDark ? 0.10 : 0.50),
                    Colors.white.withValues(alpha: 0.0),
                  ],
                ),
              ),
            ),
          ),
        ),
      ],
    );

    if (!enableBlur) return layered;

    return BackdropFilter(
      filter: ImageFilter.blur(sigmaX: blurSigma, sigmaY: blurSigma),
      child: layered,
    );
  }
}

/// Small glass pill for tags, badges, and inline status indicators.
class LiquidGlassPill extends StatelessWidget {
  const LiquidGlassPill({
    super.key,
    required this.child,
    this.padding,
    this.fillOpacity,
  });

  final Widget child;
  final EdgeInsetsGeometry? padding;
  final double? fillOpacity;

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final opacity = fillOpacity ?? (isDark ? 0.12 : 0.28);

    return Container(
      padding: padding ?? const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: opacity),
        borderRadius: BorderRadius.circular(100),
        border: Border.all(
          color: isDark
              ? Colors.white.withValues(alpha: 0.10)
              : Colors.white.withValues(alpha: 0.48),
          width: 0.6,
        ),
      ),
      child: child,
    );
  }
}
