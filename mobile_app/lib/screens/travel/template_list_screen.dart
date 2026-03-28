import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../l10n/app_localizations.dart';
import '../../services/api_service.dart';
import '../../models/learning_mode.dart';

/// 模板列表页面
class TemplateListScreen extends StatefulWidget {
  const TemplateListScreen({super.key});

  @override
  State<TemplateListScreen> createState() => _TemplateListScreenState();
}

class _TemplateListScreenState extends State<TemplateListScreen> {
  List<PlanTemplate>? _templates;
  bool _isLoading = true;

  @override
  void initState() {
    super.initState();
    _loadTemplates();
  }

  Future<void> _loadTemplates() async {
    setState(() => _isLoading = true);
    
    final apiService = ApiService();
    final result = await apiService.getMyTemplates();
    
    if (result != null && mounted) {
      setState(() {
        _templates = result.map((json) => PlanTemplate.fromJson(json)).toList();
        _isLoading = false;
      });
    } else if (mounted) {
      setState(() => _isLoading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    
    return Scaffold(
      appBar: AppBar(
        title: Text(l10n.myTemplates),
        leading: IconButton(
          icon: const Icon(Icons.arrow_back),
          onPressed: () => context.pop(),
        ),
      ),
      body: _isLoading
          ? const Center(child: CircularProgressIndicator())
          : _templates == null || _templates!.isEmpty
              ? _buildEmptyState(l10n)
              : _buildTemplateList(l10n),
    );
  }

  Widget _buildEmptyState(AppLocalizations l10n) {
    return Center(
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Icon(Icons.bookmark_border, size: 80, color: Colors.grey.shade400),
          const SizedBox(height: 16),
          Text(
            l10n.noTemplatesSaved,
            style: TextStyle(fontSize: 16, color: Colors.grey.shade600),
          ),
          const SizedBox(height: 8),
          Text(
            l10n.saveFromTravelPlan,
            style: TextStyle(fontSize: 14, color: Colors.grey.shade500),
          ),
        ],
      ),
    );
  }

  Widget _buildTemplateList(AppLocalizations l10n) {
    return RefreshIndicator(
      onRefresh: _loadTemplates,
      child: ListView.builder(
        padding: const EdgeInsets.all(16),
        itemCount: _templates!.length,
        itemBuilder: (context, index) {
          final template = _templates![index];
          return _buildTemplateCard(template, l10n);
        },
      ),
    );
  }

  Widget _buildTemplateCard(PlanTemplate template, AppLocalizations l10n) {
    return Card(
      margin: const EdgeInsets.only(bottom: 12),
      elevation: 2,
      child: InkWell(
        onTap: () => _applyTemplate(template, l10n),
        borderRadius: BorderRadius.circular(12),
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  const Icon(Icons.bookmark, color: Colors.blue, size: 24),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Text(
                      template.templateName,
                      style: const TextStyle(
                        fontSize: 18,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                  ),
                  IconButton(
                    icon: const Icon(Icons.delete_outline, color: Colors.red),
                    onPressed: () => _deleteTemplate(template, l10n),
                  ),
                ],
              ),
              const SizedBox(height: 8),
              Text(
                template.planSummary,
                style: TextStyle(color: Colors.grey.shade700),
              ),
              const SizedBox(height: 8),
              Row(
                children: [
                  Icon(Icons.access_time, size: 14, color: Colors.grey.shade600),
                  const SizedBox(width: 4),
                  Text(
                    l10n.usedNTimes(template.useCount),
                    style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
                  ),
                  const Spacer(),
                  if (template.decisionTags.isNotEmpty) ...[
                    ...template.decisionTags.take(3).map((tagKey) {
                      // 确保 tagKey 是字符串类型
                      final tagKeyStr = tagKey.toString();
                      final tag = TagLibrary.tags[tagKeyStr];
                      if (tag == null) return const SizedBox.shrink();
                      return Padding(
                        padding: const EdgeInsets.only(left: 4),
                        child: Text(tag.icon, style: const TextStyle(fontSize: 16)),
                      );
                    }),
                  ],
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }

  Future<void> _applyTemplate(PlanTemplate template, AppLocalizations l10n) async {
    showDialog(
      context: context,
      barrierDismissible: false,
      builder: (context) => Center(
        child: Card(
          child: Padding(
            padding: const EdgeInsets.all(24),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const CircularProgressIndicator(),
                const SizedBox(height: 16),
                Text(l10n.applyingTemplate),
              ],
            ),
          ),
        ),
      ),
    );

    final apiService = ApiService();
    final result = await apiService.applyTemplate(templateId: template.id);

    if (mounted) {
      Navigator.pop(context);

      if (result != null && result['success'] == true) {
        context.pop(result['plan_result']);
      } else {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(l10n.applyFailed),
          ),
        );
      }
    }
  }

  Future<void> _deleteTemplate(PlanTemplate template, AppLocalizations l10n) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(l10n.deleteTemplate),
        content: Text(l10n.deleteTemplateConfirm(template.templateName)),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: Text(l10n.cancel),
          ),
          TextButton(
            onPressed: () => Navigator.pop(context, true),
            style: TextButton.styleFrom(foregroundColor: Colors.red),
            child: Text(l10n.delete),
          ),
        ],
      ),
    );

    if (confirmed == true) {
      final apiService = ApiService();
      final result = await apiService.deleteTemplate(templateId: template.id);

      if (mounted) {
        if (result != null && result['success'] == true) {
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(content: Text(l10n.templateDeleted)),
          );
          _loadTemplates();
        } else {
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(content: Text(l10n.deleteFailed)),
          );
        }
      }
    }
  }
}
