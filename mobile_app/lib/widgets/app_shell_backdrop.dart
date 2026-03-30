import 'dart:io';

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../providers/ui_settings_provider.dart';

class AppShellBackdrop extends StatelessWidget {
  const AppShellBackdrop({super.key, required this.location});

  final String location;

  @override
  Widget build(BuildContext context) {
    final ui = context.watch<UiSettingsProvider>();

    if (ui.bgType == 'image' && ui.bgValue.isNotEmpty) {
      return Stack(
        key: ValueKey<String>(ui.bgValue),
        fit: StackFit.expand,
        children: [
          Image.file(File(ui.bgValue), fit: BoxFit.cover),
          DecoratedBox(
            decoration: BoxDecoration(
              gradient: LinearGradient(
                begin: Alignment.topCenter,
                end: Alignment.bottomCenter,
                colors: [
                  Colors.black.withValues(alpha: 0.10),
                  Colors.black.withValues(alpha: 0.03),
                  Colors.black.withValues(alpha: 0.10),
                ],
              ),
            ),
          ),
        ],
      );
    }

    return const ColoredBox(color: Colors.white);
  }
}
