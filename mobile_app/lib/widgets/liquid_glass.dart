import 'dart:ui';
import 'package:flutter/material.dart';

/// iOS 26 Liquid Glass style card.
///
/// Renders a frosted glass surface with a specular gradient (brighter at top,
/// dimmer at bottom), subtle border, and soft shadow. Designed to sit over
/// rich backgrounds (photos, gradients) and let content show through.
class LiquidGlassCard extends StatelessWidget {
  const LiquidGlassCard({
    super.key,
    required this.child,
    this.padding,
    this.borderRadius = 26,
    this.blurSigma = 22,
    this.fillOpacity,
    this.enableBlur = true,
    this.enableShadow = true,
  });

  final Widget child;
  final EdgeInsetsGeometry? padding;
  final double borderRadius;
  final double blurSigma;

  /// Base opacity for the glass fill. A vertical gradient is applied around
  /// this value (slightly brighter at top, dimmer at bottom).
  /// Defaults to 0.38 in light mode, 0.10 in dark mode.
  final double? fillOpacity;

  /// Set to false on low-end devices to skip the expensive BackdropFilter.
  final bool enableBlur;
  final bool enableShadow;

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final base = fillOpacity ?? (isDark ? 0.10 : 0.38);

    final decoration = BoxDecoration(
      borderRadius: BorderRadius.circular(borderRadius),
      gradient: LinearGradient(
        begin: const Alignment(-0.2, -1.0),
        end: const Alignment(0.2, 1.0),
        stops: const [0.0, 0.45, 1.0],
        colors: isDark
            ? [
                Colors.white.withValues(alpha: (base * 1.5).clamp(0.0, 1.0)),
                Colors.white.withValues(alpha: base),
                Colors.white.withValues(alpha: (base * 0.35).clamp(0.0, 1.0)),
              ]
            : [
                Colors.white.withValues(alpha: (base * 1.15).clamp(0.0, 1.0)),
                Colors.white.withValues(alpha: (base * 0.85).clamp(0.0, 1.0)),
                Colors.white.withValues(alpha: (base * 0.55).clamp(0.0, 1.0)),
              ],
      ),
      border: Border.all(
        color: isDark
            ? Colors.white.withValues(alpha: 0.14)
            : Colors.white.withValues(alpha: 0.62),
        width: 0.8,
      ),
      boxShadow: enableShadow
          ? [
              BoxShadow(
                color: Colors.black.withValues(alpha: isDark ? 0.28 : 0.06),
                blurRadius: 24,
                offset: const Offset(0, 8),
              ),
            ]
          : null,
    );

    final container = Container(
      padding: padding,
      decoration: decoration,
      child: child,
    );

    if (!enableBlur) return container;

    return ClipRRect(
      borderRadius: BorderRadius.circular(borderRadius),
      child: BackdropFilter(
        filter: ImageFilter.blur(sigmaX: blurSigma, sigmaY: blurSigma),
        child: container,
      ),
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
