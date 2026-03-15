import 'package:cached_network_image/cached_network_image.dart';
import 'package:flutter/material.dart';
import 'package:flutter_svg/flutter_svg.dart';

class AppShellBackdrop extends StatelessWidget {
  const AppShellBackdrop({super.key, required this.location});

  final String location;

  @override
  Widget build(BuildContext context) {
    final visual = _resolveVisual(location);

    return Stack(
      fit: StackFit.expand,
      children: [
        CachedNetworkImage(
          imageUrl: visual.photoUrl,
          fit: BoxFit.cover,
          errorWidget: (_, __, ___) => const DecoratedBox(
            decoration: BoxDecoration(
              gradient: LinearGradient(
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
                colors: [Color(0xFF2A4D69), Color(0xFF4B86B4), Color(0xFFADCBE3)],
              ),
            ),
          ),
        ),
        DecoratedBox(
          decoration: BoxDecoration(
            gradient: LinearGradient(
              begin: Alignment.topCenter,
              end: Alignment.bottomCenter,
              colors: [
                Colors.black.withValues(alpha: 0.24),
                Colors.black.withValues(alpha: 0.08),
                Colors.black.withValues(alpha: 0.20),
              ],
            ),
          ),
        ),
      ],
    );
  }

  _BackdropVisual _resolveVisual(String path) {
    if (path.startsWith('/dining')) {
      return const _BackdropVisual(
        photoUrl:
          'https://images.pexels.com/photos/457882/pexels-photo-457882.jpeg?auto=compress&cs=tinysrgb&w=1800',
        illustrationTopUrl:
          'https://unpkg.com/undraw-svg@1.0.0/svgs/breakfast.svg',
        illustrationBottomUrl:
          'https://unpkg.com/undraw-svg@1.0.0/svgs/cooking.svg',
      );
    }
    if (path.startsWith('/travel') || path.startsWith('/route') || path.startsWith('/hotel') || path.startsWith('/restaurant')) {
      return const _BackdropVisual(
        photoUrl:
          'https://images.pexels.com/photos/1174732/pexels-photo-1174732.jpeg?auto=compress&cs=tinysrgb&w=1800',
        illustrationTopUrl:
          'https://unpkg.com/undraw-svg@1.0.0/svgs/travel-mode.svg',
        illustrationBottomUrl:
          'https://unpkg.com/undraw-svg@1.0.0/svgs/destination.svg',
      );
    }
    if (path.startsWith('/user')) {
      return const _BackdropVisual(
        photoUrl:
          'https://images.pexels.com/photos/91227/pexels-photo-91227.jpeg?auto=compress&cs=tinysrgb&w=1800',
        illustrationTopUrl:
          'https://unpkg.com/undraw-svg@1.0.0/svgs/profile-pic.svg',
        illustrationBottomUrl:
          'https://unpkg.com/undraw-svg@1.0.0/svgs/personal-info.svg',
      );
    }
    if (path.startsWith('/emergency')) {
      return const _BackdropVisual(
        photoUrl:
          'https://images.pexels.com/photos/125510/pexels-photo-125510.jpeg?auto=compress&cs=tinysrgb&w=1800',
        illustrationTopUrl:
          'https://unpkg.com/undraw-svg@1.0.0/svgs/warning.svg',
        illustrationBottomUrl:
          'https://unpkg.com/undraw-svg@1.0.0/svgs/location-tracking.svg',
      );
    }

    return const _BackdropVisual(
      photoUrl:
          'https://images.pexels.com/photos/994605/pexels-photo-994605.jpeg?auto=compress&cs=tinysrgb&w=1800',
      illustrationTopUrl:
          'https://unpkg.com/undraw-svg@1.0.0/svgs/mobile-apps.svg',
      illustrationBottomUrl:
          'https://unpkg.com/undraw-svg@1.0.0/svgs/progressive-app.svg',
    );
  }
}

class _IllustrationMark extends StatelessWidget {
  const _IllustrationMark({required this.url, required this.width});

  final String url;
  final double width;

  @override
  Widget build(BuildContext context) {
    return SvgPicture.network(
      url,
      width: width,
      height: width,
      fit: BoxFit.contain,
      colorFilter: const ColorFilter.mode(Colors.white70, BlendMode.srcIn),
      placeholderBuilder: (_) => SizedBox(
        width: width,
        height: width,
        child: const Center(
          child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white54),
        ),
      ),
    );
  }
}

class _BackdropVisual {
  const _BackdropVisual({
    required this.photoUrl,
    required this.illustrationTopUrl,
    required this.illustrationBottomUrl,
  });

  final String photoUrl;
  final String illustrationTopUrl;
  final String illustrationBottomUrl;
}
