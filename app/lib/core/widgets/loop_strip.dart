import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../l10n/generated/app_localizations.dart';
import '../providers/providers.dart';
import '../theme/tokens.dart';
import '../utils/formatters.dart';

enum LoopNodeTone { ok, attention, blocked, neutral }

class LoopNodeData {
  const LoopNodeData({
    required this.title,
    required this.status,
    required this.icon,
    required this.tone,
  });

  final String title;
  final String status;
  final IconData icon;
  final LoopNodeTone tone;
}

/// Three connected nodes: Water -> Fish-to-crops -> Waste-to-soil, each with
/// icon, short label, status dot and localized status text (doc 02 §9).
class LoopStrip extends ConsumerWidget {
  const LoopStrip({
    super.key,
    this.onWaterTap,
    this.onFishTap,
    this.onWasteTap,
  });

  final VoidCallback? onWaterTap;
  final VoidCallback? onFishTap;
  final VoidCallback? onWasteTap;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final state = ref.watch(deviceStateProvider);
    final config = ref.watch(deviceConfigProvider);
    final activeAlerts = ref.watch(activeAlertsProvider);

    final rainLow =
        activeAlerts.any((a) => a.code == 'LOW_RAIN_WATER') ||
        state?.sensors.rainTank.low == true;

    final LoopNodeData water;
    if (state == null) {
      water = LoopNodeData(
        title: l10n.loopWaterTitle,
        status: l10n.loopUnavailable,
        icon: Icons.water_drop_outlined,
        tone: LoopNodeTone.neutral,
      );
    } else if (rainLow) {
      water = LoopNodeData(
        title: l10n.loopWaterTitle,
        status: l10n.loopWaterLow,
        icon: Icons.water_drop_outlined,
        tone: LoopNodeTone.blocked,
      );
    } else {
      water = LoopNodeData(
        title: l10n.loopWaterTitle,
        status: l10n.loopWaterOk,
        icon: Icons.water_drop_outlined,
        tone: LoopNodeTone.ok,
      );
    }

    final LoopNodeData fish;
    final tankTemp = state?.sensors.tankWater;
    final tempRange = config?.tankTemp;
    final minC = tempRange?.minC ?? 22;
    final maxC = tempRange?.maxC ?? 30;
    if (tankTemp == null || !tankTemp.valid || tankTemp.tempC == null) {
      fish = LoopNodeData(
        title: l10n.loopFishTitle,
        status: l10n.loopUnavailable,
        icon: Icons.set_meal_outlined,
        tone: LoopNodeTone.neutral,
      );
    } else {
      final temp = tankTemp.tempC!;
      final tempText = formatNumber(temp, maxDecimals: 1);
      if (temp > maxC) {
        fish = LoopNodeData(
          title: l10n.loopFishTitle,
          status: l10n.loopFishTooWarm(temp: tempText),
          icon: Icons.set_meal_outlined,
          tone: LoopNodeTone.attention,
        );
      } else if (temp < minC) {
        fish = LoopNodeData(
          title: l10n.loopFishTitle,
          status: l10n.loopFishTooCool(temp: tempText),
          icon: Icons.set_meal_outlined,
          tone: LoopNodeTone.attention,
        );
      } else {
        fish = LoopNodeData(
          title: l10n.loopFishTitle,
          status: l10n.loopFishOk(temp: tempText),
          icon: Icons.set_meal_outlined,
          tone: LoopNodeTone.ok,
        );
      }
    }

    final LoopNodeData waste = state == null
        ? LoopNodeData(
            title: l10n.loopWasteTitle,
            status: l10n.loopUnavailable,
            icon: Icons.compost_outlined,
            tone: LoopNodeTone.neutral,
          )
        : LoopNodeData(
            title: l10n.loopWasteTitle,
            status: l10n.loopWasteOk,
            icon: Icons.compost_outlined,
            tone: LoopNodeTone.ok,
          );

    // The waste loop is informational in H0; keep the node visible even
    // without a dedicated destination.
    final wasteTap = onWasteTap;
    final fishTap = onFishTap;

    final arrowColor = context.colors.textSecondary;
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Expanded(
          child: _LoopNode(data: water, onTap: onWaterTap),
        ),
        Padding(
          padding: const EdgeInsets.only(top: AppSpacing.s3),
          child: Icon(Icons.arrow_forward, size: 16, color: arrowColor),
        ),
        Expanded(
          child: _LoopNode(data: fish, onTap: fishTap),
        ),
        Padding(
          padding: const EdgeInsets.only(top: AppSpacing.s3),
          child: Icon(Icons.arrow_forward, size: 16, color: arrowColor),
        ),
        Expanded(
          child: _LoopNode(data: waste, onTap: wasteTap),
        ),
      ],
    );
  }
}

class _LoopNode extends StatelessWidget {
  const _LoopNode({required this.data, this.onTap});

  final LoopNodeData data;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final Color toneColor;
    switch (data.tone) {
      case LoopNodeTone.ok:
        toneColor = c.success;
      case LoopNodeTone.attention:
        toneColor = c.warning;
      case LoopNodeTone.blocked:
        toneColor = c.danger;
      case LoopNodeTone.neutral:
        toneColor = c.textSecondary;
    }
    final content = Padding(
      padding: const EdgeInsets.symmetric(
        horizontal: AppSpacing.s1,
        vertical: AppSpacing.s2,
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Stack(
            clipBehavior: Clip.none,
            children: [
              Container(
                width: 48,
                height: 48,
                decoration: BoxDecoration(
                  color: c.surfaceVariant,
                  shape: BoxShape.circle,
                ),
                child: Icon(data.icon, size: 24, color: c.textPrimary),
              ),
              Positioned(
                right: -2,
                top: -2,
                child: Container(
                  width: 14,
                  height: 14,
                  decoration: BoxDecoration(
                    color: toneColor,
                    shape: BoxShape.circle,
                    border: Border.all(color: c.surface, width: 2),
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: AppSpacing.s2),
          Text(
            data.title,
            textAlign: TextAlign.center,
            style: AppType.labelLarge.toTextStyle(color: c.textPrimary),
          ),
          const SizedBox(height: 2),
          Text(
            data.status,
            textAlign: TextAlign.center,
            style: AppType.caption.toTextStyle(color: c.textSecondary),
          ),
        ],
      ),
    );
    final semanticsLabel = AppLocalizations.of(context)
        .loopStripSemantics(title: data.title, status: data.status);
    return Semantics(
      button: onTap != null,
      label: semanticsLabel,
      child: Material(
        color: Colors.transparent,
        child: InkWell(
          onTap: onTap,
          borderRadius: AppRadius.mdAll,
          child: content,
        ),
      ),
    );
  }
}
