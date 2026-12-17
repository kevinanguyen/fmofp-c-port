#ifndef FMOFP_MISSION_MISSION_COMPUTER_HPP
#define FMOFP_MISSION_MISSION_COMPUTER_HPP

#include <array>
#include <cstddef>
#include <cstdint>

#include <fmofp/bus/built_in_test.hpp>
#include <fmofp/bus/remote_terminal.hpp>
#include <fmofp/bus/status.hpp>
#include <fmofp/icd/blocks.hpp>
#include <fmofp/icd/messages.hpp>

// The mission computer's logic (RT 6), ported from Systems/missionPlanning:
// handleRoute.py's RouteManager (the route, its progress against the aircraft's
// position, the ETEs, target insertion, threat deviation), targeting.py's
// Targeting (designated targets, their status machine and the track-quality
// decay), orderOfBattle.py's OrderOfBattle (friendly, enemy and neutral units),
// and the service around them (missionService.py, missionControl.py's
// MissionControl: the phase, the position from the FMS, the route optimisation
// around threats, the snapshot the displays read). Pure: ICD messages in, ICD
// messages and the plan block out; the tests drive it frame by frame.

namespace fmofp::mission {

constexpr std::size_t kMaxWaypoints = icd::MsnPlan::kMaxWaypoint;
constexpr std::size_t kMaxTargets = icd::MsnPlan::kMaxTarget;
constexpr std::size_t kMaxUnits = icd::MsnPlan::kMaxUnit;
constexpr std::size_t kNameChars = 8;
constexpr std::size_t kNameWords = 4;
constexpr std::size_t kAppend = static_cast<std::size_t>(-1);

// handleRoute.py
constexpr double kEarthRadiusNm = 3440.065;      // _haversine_nm's R_NM
constexpr double kReachedNm = 0.5;               // RouteManager._REACHED_NM
constexpr double kDefaultGroundSpeedKt = 450.0;  // update_position's default, and the service's when the FMS had none
constexpr double kMinGroundSpeedKt = 1.0;        // max(1.0, groundspeed_kts)
constexpr double kThreatRadiusNm = 20.0;         // deviate_from_threat's default radius
constexpr double kDeviationGain = 1.1;
// While the autopilot follows the route (v1.35) a waypoint is also passed abeam, within the turn radius at this bank
// (the flight control computer's limit): closer than that the aircraft cannot turn onto it.
constexpr double kPassBankDeg = 30.0;
// Turn anticipation and leg intercept (v1.43). A waypoint that is not fly-over is left early enough to roll onto the
// next leg (the turn radius times tan(half the course change), the change counted up to 90 degrees), and the course
// steered closes on the leg at up to kMaxInterceptDeg, one turn radius off the leg giving 45 degrees.
constexpr double kMaxTurnAnticipatedDeg = 90.0;
constexpr double kMaxInterceptDeg = 45.0;
// missionControl.py MissionControl.optimise_route_for_threats: enemy units at or above this level.
constexpr std::uint8_t kOptimiseMinThreatLevel = 2;
// targeting.py
constexpr double kTrackDecayS = 30.0;     // Targeting._TRACK_DECAY_S
constexpr double kTrackDecayStep = 0.05;  // simulate_tick: quality -= stale / 30 * 0.05 per tick
constexpr double kTrackLostBelow = 0.1;
constexpr double kAcquiredQuality = 0.5;
constexpr double kRadarMaxQuality = 1.0;
// The service's loop ran once a second: the targeting tick, at 50 frames a second.
constexpr std::uint32_t kTickFrames = 50;
constexpr std::uint32_t kFlightDataStaleFrames = 15;  // BCAST_FMS_FLIGHT_DATA is 10 Hz: three periods
constexpr std::uint32_t kAutopilotStaleFrames = 30;   // MSN_AUTOPILOT is 5 Hz: three periods
// The plan block: thirteen segments at 10 Hz take 65 frames. Republished no sooner than kPlanMinFrames after
// a change, and every kPlanRefreshFrames while a route is being flown (its ETEs move).
constexpr std::uint32_t kPlanMinFrames = 75;
constexpr std::uint32_t kPlanRefreshFrames = 150;
// The briefing block (v1.42): eleven segments at 10 Hz take 55 frames. Republished no sooner than kBriefMinFrames
// after a change, and every kBriefRefreshFrames so that a display started late hears it.
constexpr std::uint32_t kBriefMinFrames = 75;
constexpr std::uint32_t kBriefRefreshFrames = 300;
constexpr std::uint32_t kSelfTestFrames = 10;

using Name = std::array<char, kNameChars>;
using NameWords = std::array<std::uint16_t, kNameWords>;

// Eight ASCII characters in four words, the first of each pair in the high byte, 0 padding.
[[nodiscard]] NameWords pack_name(const Name& name) noexcept;
[[nodiscard]] Name unpack_name(const NameWords& words) noexcept;
[[nodiscard]] Name make_name(const char* text) noexcept;  // the first eight characters, 0-padded
[[nodiscard]] bool same_name(const Name& a, const Name& b) noexcept;

// _haversine_nm: the great-circle distance in nautical miles.
[[nodiscard]] double haversine_nm(double lat1, double lon1, double lat2, double lon2) noexcept;
// get_nav_data's bearing: atan2 of the longitude difference scaled by cos(latitude) over the latitude difference.
[[nodiscard]] double bearing_deg(double lat, double lon, double to_lat, double to_lon) noexcept;

// The radius of a level turn at kPassBankDeg and this ground speed, in nautical miles.
[[nodiscard]] double turn_radius_nm(double groundspeed_kt) noexcept;

// The navigation display's range scales (MSN_STATUS.nav_range, v1.31), in nautical miles.
constexpr std::array<std::uint8_t, 5> kNavRangesNm{10U, 20U, 40U, 80U, 160U};
constexpr std::uint8_t kNavRangeNoRouteNm = 40U;  // the scale shown when no waypoint lies ahead
constexpr std::uint8_t kNavRangeNone = 0U;        // no scale vouched for: the display draws no range ring

// The navigation display's range scale: the smallest of kNavRangesNm that holds `distance_nm`, the distance to
// the next waypoint (the largest beyond them all); kNavRangeNoRouteNm when no waypoint lies ahead
// (`route_active` false) or the distance is not a finite, non-negative number. MSN_STATUS.nav_range carries it
// while the mission computer is running.
[[nodiscard]] std::uint8_t nav_display_range(bool route_active, double distance_nm) noexcept;

struct Waypoint {
    std::uint8_t id{};
    icd::WaypointType type{icd::WaypointType::NAV};
    bool fly_over{true};
    Name name{};
    double lat{};
    double lon{};
    double alt_ft{};
    double ete_min{};     // meaningful when has_ete
    bool has_ete{false};  // None in the Python: already passed, or no route
};

// RouteManager: the ordered route, its active waypoint and the ETEs.
class RouteManager {
public:
    void init() noexcept;
    // add_waypoint: appended, or inserted before `index`. Returns the id, 0 when the route is full.
    std::uint8_t add(const Name& name, double lat, double lon, double alt_ft, icd::WaypointType type, bool fly_over,
                     std::size_t index = kAppend) noexcept;
    bool remove(std::uint8_t id) noexcept;  // remove_waypoint
    void clear() noexcept;                  // clear_route
    // update_position: the active waypoint is reached within 0.5 nm (one per call); then the ETEs. With
    // `pass_abeam` (the autopilot follows the route) it is also reached once the aircraft, within its turn radius,
    // is past the line through the waypoint square to the leg; the leg starts where the aircraft was when the
    // waypoint became active.
    void update_position(double lat, double lon, double alt_ft, double groundspeed_kt,
                         bool pass_abeam = false) noexcept;
    // insert_target: a TGT waypoint before the nearest waypoint ahead; appended when none lies ahead.
    std::uint8_t insert_target(const Name& name, double lat, double lon, double alt_ft) noexcept;
    // deviate_from_threat: the waypoints inside the radius are pushed radially outward. Returns how many moved.
    std::size_t deviate_from_threat(double threat_lat, double threat_lon,
                                    double radius_nm = kThreatRadiusNm) noexcept;

    [[nodiscard]] std::size_t count() const noexcept { return count_; }
    [[nodiscard]] std::size_t active_index() const noexcept { return active_; }
    [[nodiscard]] bool has_next() const noexcept { return active_ < count_; }
    [[nodiscard]] const Waypoint& waypoint(std::size_t i) const noexcept { return waypoints_[i]; }
    [[nodiscard]] std::size_t remaining() const noexcept { return count_ - active_; }
    [[nodiscard]] double distance_to_next_nm() const noexcept;  // 0 without a waypoint ahead
    [[nodiscard]] double bearing_to_next_deg() const noexcept;  // 0 without a waypoint ahead
    // The course to steer along the route (see kMaxInterceptDeg); 0 without a waypoint ahead.
    [[nodiscard]] double steer_course_deg() const noexcept;
    // The altitude the autopilot flies to the active waypoint; 0 without one, or for a target's own waypoint.
    [[nodiscard]] double altitude_to_next_ft() const noexcept;

private:
    void compute_etes() noexcept;
    [[nodiscard]] bool passed_abeam(const Waypoint& wp) noexcept;
    // How far before the active waypoint the turn onto the next leg starts; 0 where there is none to anticipate.
    [[nodiscard]] double turn_lead_nm(const Waypoint& wp) const noexcept;

    std::array<Waypoint, kMaxWaypoints> waypoints_{};
    std::size_t count_{0};
    std::size_t active_{0};
    std::uint8_t next_id_{1};
    double lat_{0.0};
    double lon_{0.0};
    double alt_ft_{0.0};
    double groundspeed_kt_{kDefaultGroundSpeedKt};
    double leg_lat_{0.0};  // where the leg being flown started
    double leg_lon_{0.0};
    std::uint8_t leg_id_{0};  // the waypoint that leg leads to; 0 = no leg
};

struct Target {
    bool used{false};
    std::uint8_t id{};
    icd::TargetKind kind{icd::TargetKind::UNKNOWN};
    icd::TargetStatus status{icd::TargetStatus::DESIGNATED};
    std::uint8_t priority{3};
    icd::Weapon weapon{icd::Weapon::NONE};
    double lat{};
    double lon{};
    double alt_ft{};
    double track_quality{0.0};
    double speed_kts{0.0};
    double heading_deg{0.0};
    std::uint32_t last_update_frame{0};  // Target.last_updated, in bus frames
};

// Targeting: the designated targets and their status machine.
class Targeting {
public:
    void init() noexcept;
    std::uint8_t add(icd::TargetKind kind, double lat, double lon, double alt_ft, std::uint8_t priority,
                     std::uint32_t frame) noexcept;  // add_target; 0 when the table is full
    bool remove(std::uint8_t id) noexcept;
    bool acquire(std::uint8_t id, std::uint32_t frame) noexcept;                     // DESIGNATED -> ACQUIRED, 0.5
    bool engage(std::uint8_t id, icd::Weapon weapon) noexcept;                       // ACQUIRED/TRACKING -> ENGAGED
    bool disengage(std::uint8_t id) noexcept;                                        // ENGAGED -> TRACKING
    bool mark_bda_pending(std::uint8_t id) noexcept;                                 // ENGAGED -> BDA_PENDING
    bool assess_damage(std::uint8_t id, bool destroyed) noexcept;                    // BDA_PENDING -> DESTROYED / ACQUIRED
    bool update_from_radar(std::uint8_t id, double lat, double lon, double alt_ft, double speed_kts,
                           double heading_deg, double quality, std::uint32_t frame) noexcept;
    // simulate_tick: every target's quality decays with its staleness; a tracked one below 0.1 is lost.
    // Returns true when anything changed.
    bool tick(std::uint32_t frame) noexcept;
    // get_prioritised: the indices of the targets neither destroyed nor lost, by priority then by quality
    // (highest first). Returns how many.
    std::size_t prioritised(std::array<std::size_t, kMaxTargets>& order) const noexcept;

    [[nodiscard]] std::size_t count() const noexcept { return count_; }  // slots in use, including destroyed and lost
    [[nodiscard]] const Target& target(std::size_t i) const noexcept { return targets_[i]; }
    [[nodiscard]] std::size_t find(std::uint8_t id) const noexcept;  // kMaxTargets when absent

private:
    Target* lookup(std::uint8_t id) noexcept;

    std::array<Target, kMaxTargets> targets_{};
    std::size_t count_{0};
    std::uint8_t next_id_{1};
};

struct Unit {
    std::uint8_t id{};
    icd::UnitKind kind{icd::UnitKind::UNKNOWN};
    icd::Affiliation affiliation{icd::Affiliation::UNKNOWN};
    icd::UnitStatus status{icd::UnitStatus::OPERATIONAL};
    std::uint8_t threat_level{0};
    double lat{};
    double lon{};
    double alt_ft{};
    double speed_kts{0.0};
    double heading_deg{0.0};
};

// OrderOfBattle: the units by affiliation (an unknown affiliation counts with the neutral forces).
class OrderOfBattle {
public:
    void init() noexcept;
    std::uint8_t add(icd::UnitKind kind, icd::Affiliation affiliation, icd::UnitStatus status,
                     std::uint8_t threat_level, double lat, double lon, double alt_ft) noexcept;  // 0 when full
    bool remove(std::uint8_t id) noexcept;
    bool update_position(std::uint8_t id, double lat, double lon, double alt_ft) noexcept;
    bool update_status(std::uint8_t id, icd::UnitStatus status) noexcept;

    [[nodiscard]] std::size_t count() const noexcept { return count_; }
    [[nodiscard]] const Unit& unit(std::size_t i) const noexcept { return units_[i]; }
    [[nodiscard]] std::size_t friendly() const noexcept;
    [[nodiscard]] std::size_t enemy() const noexcept;
    [[nodiscard]] std::size_t neutral() const noexcept;  // neutral and unknown
    // get_threats: enemy units at or above the level. Returns how many; their indices in `out`.
    std::size_t threats(std::uint8_t min_level, std::array<std::size_t, kMaxUnits>& out) const noexcept;

private:
    Unit* lookup(std::uint8_t id) noexcept;

    std::array<Unit, kMaxUnits> units_{};
    std::size_t count_{0};
    std::uint8_t next_id_{1};
};

// MissionControl's objectives, rules of engagement and intelligence (v1.29, MSN_BRIEF_CMD): what set_objectives,
// set_roe and update_intelligence stored, one entry per command, in fixed tables. Nothing upstream read them.
constexpr std::size_t kBriefingEntries = 8;
constexpr std::size_t kBriefingTextWords = 12;
constexpr std::size_t kBriefingTextChars = 2 * kBriefingTextWords;
constexpr std::size_t kBriefingKeyWords = 4;
constexpr std::size_t kBriefingKeyChars = 2 * kBriefingKeyWords;

struct BriefingText {
    std::array<char, kBriefingTextChars> chars{};
    std::size_t length{0};
};

struct IntelligenceItem {
    std::array<char, kBriefingKeyChars> key{};
    std::size_t key_length{0};
    BriefingText value{};
};

class Briefing {
public:
    void init() noexcept;
    // One MSN_BRIEF_CMD: ACCEPTED, FAILED when the table is full, REJECTED_INVALID for an empty text or key, NONE for
    // the NONE command.
    [[nodiscard]] icd::CmdStatus apply(const icd::MsnBriefCmd& cmd) noexcept;

    [[nodiscard]] std::size_t objective_count() const noexcept { return objective_count_; }
    [[nodiscard]] std::size_t roe_count() const noexcept { return roe_count_; }
    [[nodiscard]] std::size_t intelligence_count() const noexcept { return intelligence_count_; }
    [[nodiscard]] const BriefingText& objective(std::size_t i) const noexcept { return objectives_[i]; }
    [[nodiscard]] const BriefingText& roe(std::size_t i) const noexcept { return roe_[i]; }
    [[nodiscard]] const IntelligenceItem& intelligence(std::size_t i) const noexcept { return intelligence_[i]; }

private:
    std::array<BriefingText, kBriefingEntries> objectives_{};
    std::array<BriefingText, kBriefingEntries> roe_{};
    std::array<IntelligenceItem, kBriefingEntries> intelligence_{};
    std::size_t objective_count_{0};
    std::size_t roe_count_{0};
    std::size_t intelligence_count_{0};
};

class MissionComputer {
public:
    [[nodiscard]] Status init() noexcept;

    // The partition's frame: the FMS flight data heard by broadcast this frame, or null; the frame count; the
    // autopilot status received this frame, or null.
    void step(const icd::BcastFmsFlightData* flight, std::uint32_t frame,
              const icd::MsnAutopilot* autopilot = nullptr) noexcept;

    // Commands, each applied only when its cmd_seq is new (ICD README section 5).
    void command_mode(const icd::MsnModeCmd& cmd) noexcept;
    void command(const icd::MsnCmd& cmd) noexcept;
    void command_briefing(const icd::MsnBriefCmd& cmd) noexcept;

    // Mode code effects, relayed by the process from its RemoteTerminal.
    void reset() noexcept;
    void start_self_test() noexcept;

    // optimise_route: the route deviates from every enemy unit of threat level 2 or more. Returns the
    // waypoints moved.
    std::size_t optimise_route() noexcept;

    [[nodiscard]] const icd::MsnStatus& status() const noexcept { return status_; }
    [[nodiscard]] const icd::MsnPlan& plan() const noexcept { return plan_; }
    // True once per plan publication due: the caller then encodes plan() into the block.
    [[nodiscard]] bool take_plan_update() noexcept;
    [[nodiscard]] const icd::MsnBrief& brief() const noexcept { return brief_; }
    // True once per briefing publication due: the caller then encodes brief() into the block.
    [[nodiscard]] bool take_brief_update() noexcept;
    [[nodiscard]] icd::TerminalState state() const noexcept { return status_.state; }
    [[nodiscard]] icd::MissionPhase phase() const noexcept { return phase_; }
    [[nodiscard]] bus::BitWord bit() const noexcept { return bit_.word(); }
    // The self test's known answers: the great-circle distance, the bearing and the name packing on fixed
    // inputs (bus/built_in_test.hpp).
    [[nodiscard]] static bool known_answer_test() noexcept;
    [[nodiscard]] const RouteManager& route() const noexcept { return route_; }
    [[nodiscard]] const Targeting& targeting() const noexcept { return targeting_; }
    [[nodiscard]] const OrderOfBattle& oob() const noexcept { return oob_; }
    [[nodiscard]] const Briefing& briefing() const noexcept { return briefing_; }
    [[nodiscard]] bool position_valid() const noexcept { return position_valid_; }

private:
    void fill_status() noexcept;
    void fill_plan() noexcept;
    void fill_brief() noexcept;
    void changed() noexcept { plan_dirty_ = true; }

    icd::MsnStatus status_{};
    icd::MsnPlan plan_{};
    icd::MsnBrief brief_{};
    bool brief_dirty_{true};
    bool brief_ready_{false};
    bool brief_published_once_{false};
    std::uint32_t last_brief_frame_{0};
    std::uint8_t brief_seq_number_{0};
    RouteManager route_{};
    Targeting targeting_{};
    OrderOfBattle oob_{};
    Briefing briefing_{};
    icd::MissionPhase phase_{icd::MissionPhase::PLANNING};
    icd::CmdStatus cmd_status_{icd::CmdStatus::NONE};
    icd::CmdStatus brief_status_{icd::CmdStatus::NONE};
    bool position_valid_{false};
    bool have_flight_{false};
    std::uint32_t last_flight_frame_{0};
    bool route_flown_{false};  // MSN_AUTOPILOT.route_engaged
    std::uint32_t autopilot_frame_{0};
    std::uint32_t frame_{0};
    bool plan_dirty_{true};
    bool plan_ready_{false};
    std::uint32_t last_plan_frame_{0};
    bool plan_published_once_{false};
    std::uint8_t plan_seq_{0};
    std::uint32_t self_test_started_{0};
    bool self_test_running_{false};
    bus::BuiltInTest bit_{};
    bus::CommandSequence mode_seq_{};
    bus::CommandSequence cmd_seq_{};
    bus::CommandSequence brief_seq_{};
};

}  // namespace fmofp::mission

#endif
