import 'dart:convert';
import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:image_picker/image_picker.dart';
import 'package:path_provider/path_provider.dart';
import 'package:permission_handler/permission_handler.dart';
import 'package:provider/provider.dart';
import 'package:record/record.dart';

import '../l10n/app_localizations.dart';
import '../providers/token_provider.dart';
import '../services/api_service.dart';

/// 全局悬浮语音按钮。点击打开录音/输入界面，识别后调助手 API 并跳转。
class VoiceFab extends StatelessWidget {
  const VoiceFab({super.key});

  @override
  Widget build(BuildContext context) {
    return FloatingActionButton(
      onPressed: () => _openVoiceSheet(context),
      heroTag: 'voice_fab',
      child: const Icon(Icons.mic),
    );
  }

  void _openVoiceSheet(BuildContext context) {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      builder: (ctx) => _VoiceSheet(
        onClose: () => Navigator.of(ctx).pop(),
        onResult: (route, data, message) {
          Navigator.of(ctx).pop();
          try {
            context.read<TokenProvider>().loadBalance();
          } catch (_) {}
          if (route.isNotEmpty && context.mounted) {
            if (data != null) {
              context.push(route, extra: data);
            } else {
              context.push(route);
            }
          }
          if (message != null && message.isNotEmpty && context.mounted) {
            ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(message)));
          }
        },
      ),
    );
  }
}

class _VoiceSheet extends StatefulWidget {
  final VoidCallback onClose;
  final void Function(String route, Map<String, dynamic>? data, String? message) onResult;

  const _VoiceSheet({required this.onClose, required this.onResult});

  @override
  State<_VoiceSheet> createState() => _VoiceSheetState();
}

class _VoiceSheetState extends State<_VoiceSheet> {
  final TextEditingController _textController = TextEditingController();
  final ApiService _api = ApiService();
  final AudioRecorder _record = AudioRecorder();
  final ImagePicker _imagePicker = ImagePicker();
  bool _recording = false;
  bool _loading = false;
  String? _status;
  File? _selectedImage;

  @override
  void dispose() {
    _textController.dispose();
    _record.dispose();
    super.dispose();
  }

  Future<void> _requestMic() async {
    final status = await Permission.microphone.request();
    if (!status.isGranted) {
      if (mounted) setState(() => _status = AppLocalizations.of(context)!.needMicPermission);
      return;
    }
  }

  Future<void> _toggleRecord() async {
    if (_loading) return;
    if (_recording) {
      await _stopAndSend();
      return;
    }
    await _requestMic();
    try {
      final dir = await getTemporaryDirectory();
      final path = '${dir.path}/voice_${DateTime.now().millisecondsSinceEpoch}.m4a';
      await _record.start(const RecordConfig(encoder: AudioEncoder.aacLc), path: path);
      if (mounted) setState(() {
        _recording = true;
        _status = AppLocalizations.of(context)!.recording;
      });
    } catch (e) {
      if (mounted) setState(() => _status = AppLocalizations.of(context)!.recordFailed(e.toString()));
    }
  }

  Future<void> _stopAndSend() async {
    try {
      final path = await _record.stop();
      if (mounted) setState(() {
        _recording = false;
        _status = AppLocalizations.of(context)!.recognizing;
        _loading = true;
      });
      String? text;
      String? sttError;
      bool sttSucceeded = false;
      if (path != null && path.isNotEmpty) {
        final stt = await _api.stt(path);
        sttError = stt?['error'] as String?;
        sttSucceeded = stt != null && sttError == null;
        final raw = stt?['text'];
        text = raw is String ? raw.trim() : null;
        debugPrint('STT 结果: stt=$stt, text=$text');
      }
      if (text == null || text.isEmpty) {
        if (mounted) setState(() {
          _loading = false;
          _status = sttSucceeded
              ? AppLocalizations.of(context)!.noSpeechRecognized
              : (sttError ?? AppLocalizations.of(context)!.sttUnavailable);
        });
        return;
      }
      _textController.text = text;
      await _sendText(text);
    } catch (e) {
      if (mounted) setState(() {
        _recording = false;
        _loading = false;
        _status = AppLocalizations.of(context)!.stopRecordFailed(e.toString());
      });
    }
  }

  Future<void> _sendText(String text) async {
    final trimmed = text.trim();
    if (trimmed.isEmpty) return;
    setState(() {
      _loading = true;
      _status = AppLocalizations.of(context)!.processing;
    });
    try {
      final res = await _api.voiceAssistant(text: trimmed);
      if (!mounted) return;
      setState(() => _loading = false);
      if (res is! Map<String, dynamic>) {
        setState(() => _status = AppLocalizations.of(context)!.responseFormatError);
        return;
      }
      final ok = res['success'] as bool? ?? false;
      final route = (res['route'] as String?) ?? '';
      final data = res['data'] as Map<String, dynamic>?;
      final message = (res['message'] as String?) ?? '';
      if (ok && route.isNotEmpty) {
        widget.onResult(route, data, message.isNotEmpty ? message : null);
        return;
      }
      setState(() => _status = message.isNotEmpty ? message : AppLocalizations.of(context)!.noActionRecognized);
    } catch (e, stack) {
      if (mounted) setState(() {
        _loading = false;
        _status = AppLocalizations.of(context)!.requestFailed(e.toString());
      });
      debugPrint('语音助手请求失败: $e\n$stack');
    }
  }

  void _submitInput() {
    final t = _textController.text.trim();
    if (t.isEmpty && _selectedImage == null) return;
    if (_selectedImage != null) {
      _sendImage();
    } else {
      _sendText(t);
    }
  }

  Future<void> _pickImage() async {
    try {
      final picked = await _imagePicker.pickImage(
        source: ImageSource.gallery,
        maxWidth: 1024,
        imageQuality: 80,
      );
      if (picked == null) return;
      setState(() {
        _selectedImage = File(picked.path);
        _status = AppLocalizations.of(context)!.imageSelected;
      });
    } catch (e) {
      setState(() => _status = AppLocalizations.of(context)!.imageSelectFailed(e.toString()));
    }
  }

  Future<void> _takePhoto() async {
    try {
      final picked = await _imagePicker.pickImage(
        source: ImageSource.camera,
        maxWidth: 1024,
        imageQuality: 80,
      );
      if (picked == null) return;
      setState(() {
        _selectedImage = File(picked.path);
        _status = AppLocalizations.of(context)!.photoTaken;
      });
    } catch (e) {
      setState(() => _status = AppLocalizations.of(context)!.photoTakeFailed(e.toString()));
    }
  }

  Future<void> _sendImage() async {
    if (_selectedImage == null) return;
    setState(() {
      _loading = true;
      _status = AppLocalizations.of(context)!.recognizingImage;
    });
    try {
      final bytes = await _selectedImage!.readAsBytes();
      final base64Image = base64Encode(bytes);
      final contextText = _textController.text.trim();

      final res = await _api.recognizeMenu(
        imageBase64: base64Image,
        learningMode: false,
        recommendationMode: 'standard',
      );
      if (!mounted) return;
      setState(() => _loading = false);
      if (res is Map<String, dynamic>) {
        final ok = res['success'] as bool? ?? (res['dishes'] != null);
        if (ok) {
          widget.onResult('/dining', res, AppLocalizations.of(context)!.imageRecognized);
          return;
        }
      }
      setState(() => _status = AppLocalizations.of(context)!.imageNoResult);
    } catch (e) {
      if (mounted) setState(() {
        _loading = false;
        _status = AppLocalizations.of(context)!.imageRecognizeFailed(e.toString());
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return DraggableScrollableSheet(
      initialChildSize: 0.4,
      minChildSize: 0.25,
      maxChildSize: 0.7,
      expand: false,
      builder: (_, scrollController) => Padding(
        padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 16),
        child: ListView(
          controller: scrollController,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text(AppLocalizations.of(context)!.voiceAssistant, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
                IconButton(onPressed: widget.onClose, icon: const Icon(Icons.close)),
              ],
            ),
            const SizedBox(height: 16),
            TextField(
              controller: _textController,
              decoration: InputDecoration(
                hintText: AppLocalizations.of(context)!.voiceInputHint,
                border: const OutlineInputBorder(),
              ),
              maxLines: 2,
              enabled: !_loading,
            ),
            const SizedBox(height: 12),
            if (_status != null && _status!.isNotEmpty)
              Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: Text(_status!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
              ),
            if (_selectedImage != null)
              Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: Stack(
                  children: [
                    ClipRRect(
                      borderRadius: BorderRadius.circular(8),
                      child: Image.file(_selectedImage!, height: 100, fit: BoxFit.cover),
                    ),
                    Positioned(
                      right: 0,
                      top: 0,
                      child: GestureDetector(
                        onTap: () => setState(() => _selectedImage = null),
                        child: Container(
                          padding: const EdgeInsets.all(4),
                          decoration: const BoxDecoration(color: Colors.black54, shape: BoxShape.circle),
                          child: const Icon(Icons.close, size: 16, color: Colors.white),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            Row(
              children: [
                if (!kIsWeb)
                  Padding(
                    padding: const EdgeInsets.only(right: 8),
                    child: ElevatedButton.icon(
                      onPressed: _loading ? null : _toggleRecord,
                      icon: Icon(_recording ? Icons.stop : Icons.mic),
                      label: Text(_recording ? AppLocalizations.of(context)!.stopAndRecognize : AppLocalizations.of(context)!.record),
                    ),
                  ),
                if (!kIsWeb)
                  Padding(
                    padding: const EdgeInsets.only(right: 8),
                    child: IconButton.outlined(
                      onPressed: _loading ? null : _pickImage,
                      icon: const Icon(Icons.photo_library),
                      tooltip: AppLocalizations.of(context)!.gallery,
                    ),
                  ),
                if (!kIsWeb)
                  Padding(
                    padding: const EdgeInsets.only(right: 8),
                    child: IconButton.outlined(
                      onPressed: _loading ? null : _takePhoto,
                      icon: const Icon(Icons.camera_alt),
                      tooltip: AppLocalizations.of(context)!.camera,
                    ),
                  ),
                FilledButton(
                  onPressed: _loading ? null : _submitInput,
                  child: Text(AppLocalizations.of(context)!.send),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
