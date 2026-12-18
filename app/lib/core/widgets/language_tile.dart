import 'package:material_ui/material_ui.dart';

import '../providers/locale_controller.dart';
import '../theme/tokens.dart';

/// Radio row for one language using its native name, with a check icon when
/// selected. Selection applies immediately (handled by the caller).
class LanguageTile extends StatelessWidget {
  const LanguageTile({
    super.key,
    required this.language,
    required this.selected,
    required this.onTap,
  });

  final AppLanguage language;
  final bool selected;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Semantics(
      selected: selected,
      inMutuallyExclusiveGroup: true,
      button: true,
      label: language.nativeName,
      child: InkWell(
        onTap: onTap,
        borderRadius: AppRadius.mdAll,
        child: Container(
          constraints: const BoxConstraints(minHeight: 56),
          padding: const EdgeInsets.symmetric(
            horizontal: AppSpacing.s3,
            vertical: AppSpacing.s3,
          ),
          decoration: BoxDecoration(
            color: selected ? c.primaryContainer : c.surface,
            borderRadius: AppRadius.mdAll,
            border: Border.all(
              color: selected ? c.primary : c.outline,
              width: selected ? 1.5 : 1,
            ),
          ),
          child: Row(
            children: [
              Icon(
                selected
                    ? Icons.radio_button_checked
                    : Icons.radio_button_unchecked,
                color: selected ? c.onPrimaryContainer : c.textSecondary,
                size: 22,
              ),
              const SizedBox(width: AppSpacing.s3),
              Expanded(
                child: Text(
                  language.nativeName,
                  style: AppType.titleMedium.toTextStyle(
                    color: selected ? c.onPrimaryContainer : c.textPrimary,
                  ),
                ),
              ),
              if (selected)
                Icon(Icons.check, color: c.onPrimaryContainer, size: 22),
            ],
          ),
        ),
      ),
    );
  }
}
