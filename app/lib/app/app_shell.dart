import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/providers/providers.dart';
import '../core/theme/tokens.dart';
import '../core/widgets/widgets.dart';
import '../features/dashboard/home_screen.dart';
import '../features/settings/more_screen.dart';
import '../features/trial/trial_screen.dart';
import '../features/water/water_screen.dart';
import '../features/zones/zones_screen.dart';
import '../l10n/generated/app_localizations.dart';

/// Root signed-in shell: persistent global banners, five tab destinations
/// kept alive in an [IndexedStack], and the Material 3 bottom navigation bar
/// (doc 02 §8.1, §8.3).
class AppShell extends ConsumerStatefulWidget {
  const AppShell({super.key});

  @override
  ConsumerState<AppShell> createState() => _AppShellState();
}

class _AppShellState extends ConsumerState<AppShell> {
  int _index = 0;

  void _openTab(int index) {
    if (index == _index) return;
    setState(() => _index = index);
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final hasCritical = ref.watch(activeCriticalAlertsProvider).isNotEmpty;
    final wateringZones = ref.watch(wateringZoneCountProvider);
    final hasWaterAlert = ref
        .watch(activeAlertsProvider)
        .any((alert) => alert.isWaterQualityAlert);

    return Scaffold(
      backgroundColor: c.background,
      body: SafeArea(
        bottom: false,
        child: Column(
          children: [
            const DemoRibbon(),
            const OfflineBanner(),
            Expanded(
              child: IndexedStack(
                index: _index,
                children: [
                  HomeScreen(onOpenTab: _openTab),
                  const ZonesScreen(),
                  const WaterScreen(),
                  const InsightsScreen(),
                  const MoreScreen(),
                ],
              ),
            ),
          ],
        ),
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _index,
        onDestinationSelected: _openTab,
        destinations: [
          NavigationDestination(
            icon: _dotIcon(Icons.home_outlined, hasCritical, c.danger),
            selectedIcon: _dotIcon(Icons.home, hasCritical, c.danger),
            label: l10n.navHome,
          ),
          NavigationDestination(
            icon: _countIcon(Icons.grass_outlined, wateringZones, c),
            selectedIcon: _countIcon(Icons.grass, wateringZones, c),
            label: l10n.navZones,
          ),
          NavigationDestination(
            icon: _dotIcon(Icons.water_drop_outlined, hasWaterAlert, c.danger),
            selectedIcon: _dotIcon(Icons.water_drop, hasWaterAlert, c.danger),
            label: l10n.navWater,
          ),
          NavigationDestination(
            icon: const Icon(Icons.science_outlined),
            selectedIcon: const Icon(Icons.science),
            label: l10n.navInsights,
          ),
          NavigationDestination(
            icon: const Icon(Icons.menu_open),
            selectedIcon: const Icon(Icons.more_horiz),
            label: l10n.navMore,
          ),
        ],
      ),
    );
  }

  Widget _dotIcon(IconData icon, bool showDot, Color dotColor) {
    if (!showDot) return Icon(icon);
    return Badge(smallSize: 8, backgroundColor: dotColor, child: Icon(icon));
  }

  Widget _countIcon(IconData icon, int count, FarmLoopColors c) {
    if (count <= 0) return Icon(icon);
    return Badge(
      backgroundColor: c.primary,
      textColor: c.onPrimary,
      label: Text('$count'),
      child: Icon(icon),
    );
  }
}
