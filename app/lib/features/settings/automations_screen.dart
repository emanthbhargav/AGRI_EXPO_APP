import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/models/device.dart';
import '../../core/providers/providers.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/formatters.dart';
import '../../core/widgets/widgets.dart';
import '../../l10n/generated/app_localizations.dart';

/// S-15 Automations (read-only): thresholds and limits running locally on the
/// controller (doc 02 §10.11).
class AutomationsScreen extends ConsumerWidget {
  const AutomationsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final config = ref.watch(deviceConfigProvider);
    final appBar = AppBar(title: Text(l10n.automationsTitle));

    if (config == null) {
      return Scaffold(
        backgroundColor: c.background,
        appBar: appBar,
        body: RefreshIndicator(
          onRefresh: () => ref.read(liveDataProvider.notifier).refresh(),
          child: LayoutBuilder(
            builder: (context, constraints) => SingleChildScrollView(
              physics: const AlwaysScrollableScrollPhysics(),
              child: ConstrainedBox(
                constraints: BoxConstraints(minHeight: constraints.maxHeight),
                child: Center(
                  child: EmptyState(
                    icon: Icons.tune,
                    title: l10n.automationsTitle,
                    body: l10n.automationsUnavailable,
                    action: SecondaryButton(
                      label: l10n.actionRetry,
                      icon: Icons.refresh,
                      expand: false,
                      onPressed: () {
                        ref.read(liveDataProvider.notifier).refresh();
                      },
                    ),
                  ),
                ),
              ),
            ),
          ),
        ),
      );
    }

    final pad = AppSpacing.screenPadding(MediaQuery.sizeOf(context).width);
    final irrigationLines = <String>[
      l10n.automationsManualMax(seconds: config.manualMaxS),
    ];
    for (final ZoneConfig zone in config.zones) {
      irrigationLines
        ..add(
          l10n.automationsZoneRule(
            zone: zone.zone,
            onBelow: zone.onBelowPct.round(),
            offAbove: zone.offAbovePct.round(),
          ),
        )
        ..add(
          l10n.automationsLimits(
            maxRunS: zone.maxRunS,
            cooldownS: zone.cooldownS,
            dailyS: zone.maxRuntimePerDayS,
          ),
        )
        ..add(l10n.automationsCalibration(dry: zone.dryRaw, wet: zone.wetRaw));
    }

    final mist = config.mist;
    final mistLines = <String>[
      l10n.automationsMistRule(
        onBelow: mist.onBelowRh.round(),
        offAbove: mist.offAboveRh.round(),
      ),
      l10n.automationsMistManualMax(seconds: mist.manualMaxS),
      l10n.automationsLimits(
        maxRunS: mist.maxRunS,
        cooldownS: mist.cooldownS,
        dailyS: mist.maxRuntimePerDayS,
      ),
    ];

    final aquaponics = config.aquaponics;
    final aquaponicsLines = <String>[
      l10n.automationsReturnPumpModeOn,
      l10n.automationsAeratorPauseMax(seconds: aquaponics.aeratorPauseMaxS),
      l10n.automationsReturnPauseMax(seconds: aquaponics.returnPumpPauseMaxS),
    ];

    final tankTemp = config.tankTemp;
    final tankTempLines = <String>[
      l10n.automationsTankTempRange(
        min: formatNumber(tankTemp.minC, maxDecimals: 1),
        max: formatNumber(tankTemp.maxC, maxDecimals: 1),
      ),
      l10n.automationsTankTempOffset(
        offset: formatNumber(tankTemp.offsetC, maxDecimals: 1),
      ),
    ];

    final sampling = config.sampling;
    final samplingLines = <String>[
      l10n.automationsSamplingSensors(ms: sampling.sensorMs),
      l10n.automationsSamplingTemp(ms: sampling.tempMs),
      l10n.automationsSamplingPublish(s: sampling.statePublishS),
      l10n.automationsSamplingRetain(s: sampling.stateRetainS),
    ];

    final safety = config.safety;
    final safetyLines = <String>[
      l10n.automationsSafetyTtl(s: safety.commandTtlS),
      l10n.automationsSafetyFloat(ms: safety.floatDebounceMs),
      l10n.automationsSafetyEstop(ms: safety.estopDebounceMs),
    ];

    return Scaffold(
      backgroundColor: c.background,
      appBar: appBar,
      body: RefreshIndicator(
        onRefresh: () => ref.read(liveDataProvider.notifier).refresh(),
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: EdgeInsets.fromLTRB(pad, AppSpacing.s4, pad, AppSpacing.s8),
          children: [
            Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(
                  maxWidth: AppLayout.maxContentWidthMedium,
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Container(
                      width: double.infinity,
                      padding: const EdgeInsets.all(AppSpacing.s4),
                      decoration: BoxDecoration(
                        color: c.waterContainer,
                        borderRadius: AppRadius.mdAll,
                      ),
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Icon(
                            Icons.info_outline,
                            size: AppIconSizes.inline,
                            color: c.onWaterContainer,
                          ),
                          const SizedBox(width: AppSpacing.s3),
                          Expanded(
                            child: Text(
                              l10n.automationsNote,
                              style: AppType.bodyMedium.toTextStyle(
                                color: c.onWaterContainer,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: AppSpacing.s4),
                    _AutomationSection(
                      icon: Icons.water_drop_outlined,
                      title: l10n.automationsIrrigationTitle,
                      explanation: l10n.automationsIrrigationExplain,
                      lines: irrigationLines,
                    ),
                    const SizedBox(height: AppSpacing.s4),
                    _AutomationSection(
                      icon: Icons.air,
                      title: l10n.automationsMistTitle,
                      explanation: l10n.automationsMistExplain,
                      lines: mistLines,
                    ),
                    const SizedBox(height: AppSpacing.s4),
                    _AutomationSection(
                      icon: Icons.set_meal_outlined,
                      title: l10n.automationsAquaponicsTitle,
                      explanation: l10n.automationsAquaponicsExplain,
                      lines: aquaponicsLines,
                    ),
                    const SizedBox(height: AppSpacing.s4),
                    _AutomationSection(
                      icon: Icons.device_thermostat,
                      title: l10n.automationsTankTempTitle,
                      explanation: l10n.automationsTankTempExplain,
                      lines: tankTempLines,
                    ),
                    const SizedBox(height: AppSpacing.s4),
                    _AutomationSection(
                      icon: Icons.timeline,
                      title: l10n.automationsSamplingTitle,
                      explanation: l10n.automationsSamplingExplain,
                      lines: samplingLines,
                    ),
                    const SizedBox(height: AppSpacing.s4),
                    _AutomationSection(
                      icon: Icons.health_and_safety_outlined,
                      title: l10n.automationsSafetyTitle,
                      explanation: l10n.automationsSafetyExplain,
                      lines: safetyLines,
                    ),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _AutomationSection extends StatelessWidget {
  const _AutomationSection({
    required this.icon,
    required this.title,
    required this.explanation,
    required this.lines,
  });

  final IconData icon;
  final String title;
  final String explanation;
  final List<String> lines;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.cardPadding),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Padding(
                  padding: const EdgeInsets.only(top: 1),
                  child: Icon(icon, size: 22, color: c.primary),
                ),
                const SizedBox(width: AppSpacing.s2),
                Expanded(child: Text(title, style: context.text.titleMedium)),
              ],
            ),
            const SizedBox(height: AppSpacing.s2),
            Text(
              explanation,
              style: AppType.bodyMedium.toTextStyle(color: c.textSecondary),
            ),
            if (lines.isNotEmpty) ...[
              const SizedBox(height: AppSpacing.s3),
              for (var i = 0; i < lines.length; i++)
                Padding(
                  padding: EdgeInsets.only(
                    bottom: i == lines.length - 1 ? 0 : AppSpacing.s2,
                  ),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Padding(
                        padding: const EdgeInsets.only(top: 7),
                        child: Icon(Icons.circle, size: 5, color: c.primary),
                      ),
                      const SizedBox(width: AppSpacing.s2),
                      Expanded(
                        child: Text(
                          lines[i],
                          style: AppType.bodyMedium.toTextStyle(
                            color: c.textPrimary,
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
            ],
          ],
        ),
      ),
    );
  }
}
