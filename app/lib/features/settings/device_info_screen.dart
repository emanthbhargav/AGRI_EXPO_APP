import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/providers/providers.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/formatters.dart';
import '../../core/widgets/widgets.dart';
import '../../l10n/generated/app_localizations.dart';

/// S-14 Device info: read-only controller, firmware, connection and config
/// state (doc 02 §10.11).
class DeviceInfoScreen extends ConsumerWidget {
  const DeviceInfoScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final device = ref.watch(deviceProvider);
    final state = ref.watch(deviceStateProvider);
    final config = ref.watch(deviceConfigProvider);
    final online = ref.watch(deviceOnlineProvider);
    ref.watch(tickProvider);
    final now = ref.watch(nowProvider)();
    final dataAge = ref.watch(deviceDataAgeProvider);
    final stale = ref.watch(isStaleProvider);
    final offline = ref.watch(isOfflineProvider);

    final appBar = AppBar(title: Text(l10n.deviceInfoTitle));

    if (device == null) {
      return Scaffold(
        backgroundColor: c.background,
        appBar: appBar,
        body: RefreshIndicator(
          onRefresh: () => _refresh(ref),
          child: LayoutBuilder(
            builder: (context, constraints) => SingleChildScrollView(
              physics: const AlwaysScrollableScrollPhysics(),
              child: ConstrainedBox(
                constraints: BoxConstraints(minHeight: constraints.maxHeight),
                child: Center(
                  child: EmptyState(
                    icon: Icons.sensors_off,
                    title: l10n.deviceInfoTitle,
                    body: l10n.deviceInfoNoDevice,
                    action: SecondaryButton(
                      label: l10n.actionRetry,
                      icon: Icons.refresh,
                      expand: false,
                      onPressed: () {
                        _refresh(ref);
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

    final fwFromState = state?.fw.trim() ?? '';
    final fwFromDevice = device.firmwareVersion?.trim() ?? '';
    final firmware = fwFromState.isNotEmpty
        ? fwFromState
        : (fwFromDevice.isNotEmpty ? fwFromDevice : l10n.deviceInfoNotReported);
    final isSimulator = device.isSimulator || state?.isSimulator == true;
    final source = isSimulator ? l10n.sourceSimulator : l10n.sourceDevice;
    final lastSeen = device.lastSeenAt == null
        ? l10n.timeUnknown
        : '${formatRelativeTime(l10n, device.lastSeenAt, now)}\n'
              '${formatAbsoluteDateTime(device.lastSeenAt)}';
    final rssi = state?.wifiRssiDbm;
    final signal = rssi == null
        ? l10n.deviceInfoNotReported
        : l10n.deviceInfoSignalValue(dbm: rssi);
    final appliedVersion =
        device.configAppliedVersion?.toString() ?? l10n.deviceInfoNotReported;
    final appliedHashRaw = device.configAppliedHash?.trim() ?? '';
    final appliedHash = appliedHashRaw.isEmpty
        ? l10n.deviceInfoNotReported
        : appliedHashRaw;
    final latestVersion = config == null
        ? l10n.deviceInfoNotReported
        : config.configVersion.toString();
    final configMatches =
        config != null && device.configAppliedVersion == config.configVersion;
    final configChip = config == null
        ? null
        : StatusChip(
            label: configMatches
                ? l10n.deviceInfoConfigApplied
                : l10n.deviceInfoConfigPending,
            variant: configMatches
                ? StatusChipVariant.ok
                : StatusChipVariant.warning,
            icon: configMatches ? Icons.check_circle_outline : Icons.schedule,
          );

    final pad = AppSpacing.screenPadding(MediaQuery.sizeOf(context).width);

    return Scaffold(
      backgroundColor: c.background,
      appBar: appBar,
      body: RefreshIndicator(
        onRefresh: () => _refresh(ref),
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
                    if (stale && !offline)
                      Padding(
                        padding: const EdgeInsets.only(bottom: AppSpacing.s4),
                        child: AlertBanner(
                          tone: AlertBannerTone.warning,
                          icon: Icons.schedule,
                          title: l10n.staleBanner(
                            age: formatRelativeTime(
                              l10n,
                              dataAge == null ? null : now.subtract(dataAge),
                              now,
                            ),
                          ),
                        ),
                      ),
                    Card(
                      child: Padding(
                        padding: const EdgeInsets.all(AppSpacing.cardPadding),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            InfoRow(
                              label: l10n.deviceInfoName,
                              value: device.name.trim().isEmpty
                                  ? l10n.deviceInfoNotReported
                                  : device.name.trim(),
                            ),
                            InfoRow(
                              label: l10n.deviceInfoId,
                              value: device.id.trim().isEmpty
                                  ? l10n.deviceInfoNotReported
                                  : device.id.trim(),
                              monospaceValue: device.id.trim().isNotEmpty,
                            ),
                            InfoRow(
                              label: l10n.deviceInfoHardwareRev,
                              value: device.hardwareRev.trim().isEmpty
                                  ? l10n.deviceInfoNotReported
                                  : device.hardwareRev.trim(),
                            ),
                            InfoRow(
                              label: l10n.deviceInfoFirmware,
                              value: firmware,
                            ),
                            InfoRow(
                              label: l10n.deviceInfoSource,
                              value: source,
                            ),
                            Padding(
                              padding: const EdgeInsets.symmetric(
                                vertical: AppSpacing.s2,
                              ),
                              child: Row(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Expanded(
                                    flex: 4,
                                    child: Text(
                                      l10n.deviceInfoConnection,
                                      style: AppType.bodyMedium.toTextStyle(
                                        color: c.textSecondary,
                                      ),
                                    ),
                                  ),
                                  const SizedBox(width: AppSpacing.s3),
                                  Flexible(
                                    flex: 5,
                                    child: Align(
                                      alignment: Alignment.centerRight,
                                      child: StatusChip(
                                        label: online
                                            ? l10n.deviceInfoOnline
                                            : l10n.deviceInfoOffline,
                                        variant: online
                                            ? StatusChipVariant.ok
                                            : StatusChipVariant.neutral,
                                        icon: online
                                            ? Icons.wifi
                                            : Icons.wifi_off,
                                      ),
                                    ),
                                  ),
                                ],
                              ),
                            ),
                            InfoRow(
                              label: l10n.deviceInfoLastSeen,
                              value: lastSeen,
                            ),
                            InfoRow(
                              label: l10n.deviceInfoSignal,
                              value: signal,
                            ),
                          ],
                        ),
                      ),
                    ),
                    const SizedBox(height: AppSpacing.s4),
                    Card(
                      child: Padding(
                        padding: const EdgeInsets.all(AppSpacing.cardPadding),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            InfoRow(
                              label: l10n.deviceInfoConfigVersion,
                              value: appliedVersion,
                            ),
                            InfoRow(
                              label: l10n.deviceInfoConfigHash,
                              value: appliedHash,
                              monospaceValue: appliedHashRaw.isNotEmpty,
                            ),
                            _ChippedInfoRow(
                              label: l10n.deviceInfoLatestConfigVersion,
                              value: latestVersion,
                              chip: configChip,
                            ),
                          ],
                        ),
                      ),
                    ),
                    const SizedBox(height: AppSpacing.s4),
                    Text(
                      l10n.deviceInfoReadOnlyNote,
                      style: AppType.caption.toTextStyle(
                        color: c.textSecondary,
                      ),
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

  Future<void> _refresh(WidgetRef ref) {
    return ref.read(liveDataProvider.notifier).refresh();
  }
}

class _ChippedInfoRow extends StatelessWidget {
  const _ChippedInfoRow({required this.label, required this.value, this.chip});

  final String label;
  final String value;
  final Widget? chip;

  @override
  Widget build(BuildContext context) {
    if (chip == null) return InfoRow(label: label, value: value);
    final c = context.colors;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: AppSpacing.s2),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(
                flex: 4,
                child: Text(
                  label,
                  style: AppType.bodyMedium.toTextStyle(color: c.textSecondary),
                ),
              ),
              const SizedBox(width: AppSpacing.s3),
              Expanded(
                flex: 5,
                child: Text(
                  value,
                  textAlign: TextAlign.end,
                  style: AppType.bodyMedium.toTextStyle(color: c.textPrimary),
                ),
              ),
            ],
          ),
          const SizedBox(height: AppSpacing.s2),
          Align(alignment: Alignment.centerRight, child: chip!),
        ],
      ),
    );
  }
}
