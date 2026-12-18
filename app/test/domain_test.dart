import 'package:farm_loop/core/domain/command_lifecycle.dart';
import 'package:farm_loop/core/domain/flow_estimates.dart';
import 'package:farm_loop/core/domain/freshness.dart';
import 'package:farm_loop/core/domain/zone_status.dart';
import 'package:farm_loop/core/models/command.dart';
import 'package:farm_loop/core/models/water_test.dart';
import 'package:flutter_test/flutter_test.dart';

import 'helpers/fixtures.dart';

void main() {
  group('command lifecycle', () {
    test('Running requires authoritative actuatorOn == true', () {
      final accepted = makeCommand(
        id: 'c1',
        status: CommandStatus.accepted,
        issuedAt: kTestNow,
        expiresAt: kTestNow.add(const Duration(seconds: 30)),
      );
      expect(
        commandUiStatus(accepted, actuatorOn: false, now: kTestNow),
        CommandUiStatus.sending,
      );
      expect(
        commandUiStatus(accepted, actuatorOn: true, now: kTestNow),
        CommandUiStatus.running,
      );
    });

    test('status mapping covers pending, sent, completed and errors', () {
      expect(
        commandUiStatus(
          makeCommand(id: 'p', status: CommandStatus.pending),
          actuatorOn: false,
          now: kTestNow,
        ),
        CommandUiStatus.sending,
      );
      expect(
        commandUiStatus(
          makeCommand(id: 's', status: CommandStatus.sent),
          actuatorOn: false,
          now: kTestNow,
        ),
        CommandUiStatus.sending,
      );
      expect(
        commandUiStatus(
          makeCommand(id: 'd', status: CommandStatus.completed),
          actuatorOn: false,
          now: kTestNow,
        ),
        CommandUiStatus.completed,
      );
      expect(
        commandUiStatus(
          makeCommand(id: 'r', status: CommandStatus.rejected),
          actuatorOn: false,
          now: kTestNow,
        ),
        CommandUiStatus.rejected,
      );
      // Pending past expires_at maps to expired.
      expect(
        commandUiStatus(
          makeCommand(
            id: 'e',
            status: CommandStatus.pending,
            issuedAt: kTestNow.subtract(const Duration(seconds: 40)),
            expiresAt: kTestNow.subtract(const Duration(seconds: 10)),
          ),
          actuatorOn: false,
          now: kTestNow,
        ),
        CommandUiStatus.expired,
      );
    });

    test('latestCommandFor selects newest by issuedAt and target filter', () {
      final older = makeCommand(
        id: 'old',
        issuedAt: kTestNow.subtract(const Duration(minutes: 1)),
      );
      final newer = makeCommand(
        id: 'new',
        status: CommandStatus.completed,
        issuedAt: kTestNow,
      );
      final otherZone = makeCommand(
        id: 'z2',
        target: 'irrigation.zone.2',
        issuedAt: kTestNow.add(const Duration(seconds: 1)),
      );
      final latest = latestCommandFor([
        older,
        newer,
        otherZone,
      ], target: 'irrigation.zone.1');
      expect(latest?.id, 'new');
      expect(busyCommandKeys([older, newer]), {'irrigation.zone.1'});
    });
  });

  group('flow estimates', () {
    test('estimated litres use runtime x flow / 60 rounded to 0.1', () {
      expect(estimateLitres(90, 0.8), 1.2);
      expect(estimateLitres(150, 0.8), 2.0);
      expect(estimateLitres(60, null), isNull);
      expect(
        computeDeltaLitres(
          fixedRuntimeS: 735,
          fixedFlowLpm: 0.8,
          sensorRuntimeS: 560,
          sensorFlowLpm: 0.8,
        ),
        -2.3,
      );
    });

    test('water today sums zone runtimes and calibrated litres', () {
      final summary = computeWaterToday(makeStateSnapshot().state, const {
        1: 0.8,
        2: 0.8,
      });
      expect(summary.totalRuntimeS, 150);
      expect(summary.estimatedLitres, 2.0);
      expect(summary.hasFlowCalibration, isTrue);
      expect(summary.hasUncalibratedRuntime, isFalse);
    });
  });

  group('safety/status derivation', () {
    test('low rain water and E-stop block manual irrigation', () {
      final low = makeStateSnapshot(
        rainLow: true,
        blockedBy: 'LOW_RAIN_WATER',
      ).state;
      expect(
        manualRunBlockReasonFor(
          zone: 1,
          state: low,
          appOnline: true,
          deviceOnline: true,
          canOperate: true,
        ),
        RunBlockReason.rainTankLow,
      );
      final estop = makeStateSnapshot(
        estopEngaged: true,
        blockedBy: 'E_STOP_ENGAGED',
      ).state;
      expect(
        manualRunBlockReasonFor(
          zone: 1,
          state: estop,
          appOnline: true,
          deviceOnline: true,
          canOperate: true,
        ),
        RunBlockReason.estop,
      );
      final ok = makeStateSnapshot().state;
      expect(
        manualRunBlockReasonFor(
          zone: 1,
          state: ok,
          appOnline: false,
          deviceOnline: true,
          canOperate: true,
        ),
        RunBlockReason.offline,
      );
      expect(
        manualRunBlockReasonFor(
          zone: 1,
          state: ok,
          appOnline: true,
          deviceOnline: true,
          canOperate: false,
        ),
        RunBlockReason.notPermitted,
      );
      expect(
        manualRunBlockReasonFor(
          zone: 1,
          state: ok,
          appOnline: true,
          deviceOnline: true,
          canOperate: true,
        ),
        RunBlockReason.none,
      );
      expect(buildZoneView(zone: 1, state: low).status, ZoneStatus.blocked);
    });

    test('demo kind never hides simulator or seeded sources', () {
      expect(computeDemoKind(makeSnapshot()), DemoKind.simulated);
      final seeded = makeSnapshot(
        device: makeDevice(source: 'device'),
        stateSnapshot: makeStateSnapshot(source: 'device'),
      );
      expect(computeDemoKind(seeded), DemoKind.seeded);
    });

    test('water test assessment flags out-of-range values', () {
      final ok = makeWaterTest(id: 'ok');
      expect(ok.assessment.anyOutOfRange, isFalse);
      final high = makeWaterTest(id: 'high', ph: 8.9);
      expect(high.assessment.ph, ParameterStatus.above);
      expect(high.assessment.anyOutOfRange, isTrue);
      final lowPh = makeWaterTest(id: 'low', ph: 6.0);
      expect(lowPh.assessment.ph, ParameterStatus.below);
      final ammonia = makeWaterTest(id: 'amm', ammoniaPpm: 0.5);
      expect(ammonia.assessment.ammonia, ParameterStatus.above);
      final nitrite = makeWaterTest(id: 'nit', nitritePpm: 0.5);
      expect(nitrite.assessment.nitrite, ParameterStatus.above);
    });
  });
}
