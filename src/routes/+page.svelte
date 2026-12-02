<script lang="ts">
	import { onMount } from 'svelte';
	import type { PageData } from './$types';
	import type { DeferredTrainingData } from '$lib/types/training';
	import {
		Card,
		Button,
		Callout,
		Loading,
		Error as ErrorComponent,
		LazyChart,
		AnimatedNumber
	} from '$lib/components/ui';
	import {
		VolumeChart,
		BigThreeChart,
		ExerciseDistributionChart,
		CalendarHeatmap,
		WorkoutFrequencyChart,
		DayOfWeekChart,
		PowerliftingTotalChart,
		RelativeStrengthChart,
		ProgramComparisonChart,
		HeartRateChart
	} from '$lib/components/charts';
	import {
		PRTable,
		DaysSincePR,
		BarTravelCard,
		PlateMilestonesGrid,
		TrainingJourney
	} from '$lib/components/cards';
	import { unitSystem, theme } from '$lib/stores';
	import { formatCompactNumber, formatNumber, lbsToKg, milesToKm } from '$lib/utils';
	import { loadDeferredData } from '$lib/utils/dataLoader';
	import {
		Calendar,
		Dumbbell,
		Clock,
		Route,
		Repeat,
		Trophy,
		Flame,
		Activity,
		Moon,
		Sun,
		AlertTriangle
	} from 'lucide-svelte';

	// Get data from page load (core data only)
	let { data }: { data: PageData } = $props();

	// Check for data loading errors
	const hasError = $derived(data.error !== undefined);

	// State for deferred data
	let deferredData = $state<DeferredTrainingData | null>(null);
	let deferredDataLoading = $state(true);
	let deferredDataError = $state<string | null>(null);

	// Load deferred data on mount
	// TODO: Implement intersection observer to load only when sections scroll into view
	onMount(async () => {
		try {
			const deferred = await loadDeferredData();
			deferredData = deferred;
			deferredDataLoading = false;
		} catch (error) {
			console.error('Failed to load deferred data:', error);
			deferredDataError = error instanceof Error ? error.message : 'Failed to load additional data';
			deferredDataLoading = false;
		}
	});

	// Core data (always available from initial page load)
	const coreData = $derived(data.coreData || {});
	const summary = $derived(
		coreData.summary || {
			totalWorkouts: 0,
			totalVolumeLbs: 0,
			totalHours: 0,
			totalReps: 0,
			totalSets: 0
		}
	);
	const barTravel = $derived(
		coreData.barTravel || {
			total: { miles: 0, km: 0 },
			landmarks: { everestClimbs: 0 }
		}
	);
	// Transform powerliftingTotals.clubMilestones from object to clubs array
	interface ClubMilestoneRaw {
		totalLbs: number;
		date: string;
	}

	// The raw data has clubMilestones as an object, but type definition has clubs array
	const powerliftingTotals = $derived.by(() => {
		// eslint-disable-next-line @typescript-eslint/no-explicit-any
		const raw = coreData.powerliftingTotals as any;
		return {
			...(coreData.powerliftingTotals || { current: { totalLbs: 0 } }),
			clubs: Object.entries(raw?.clubMilestones || {}).map(([name, milestone]) => {
				const m = milestone as ClubMilestoneRaw;
				return {
					name: `${name}lb Club`,
					totalLbs: m?.totalLbs || 0,
					dateAchieved: m?.date || ''
				};
			})
		};
	});
	const allTimePRs = $derived(coreData.allTimePRs || {});
	const daysSinceLastPR = $derived(coreData.daysSinceLastPR || {});

	// Volume time series with both core and deferred data
	const volumeTimeSeries = $derived({
		daily: deferredData?.volumeTimeSeriesDaily || [],
		weekly: coreData.volumeTimeSeries?.weekly || [],
		monthly: coreData.volumeTimeSeries?.monthly || [],
		yearly: coreData.volumeTimeSeries?.yearly || []
	});

	// Deferred data (loaded after initial render)
	const bigThreeE1RM = $derived(
		deferredData?.bigThreeE1RM || {
			squat: { exerciseName: 'Squat', e1rmHistory: [] },
			bench: { exerciseName: 'Bench Press', e1rmHistory: [] },
			deadlift: { exerciseName: 'Deadlift', e1rmHistory: [] },
			ohp: { exerciseName: 'Overhead Press', e1rmHistory: [] }
		}
	);
	const exerciseProgress = $derived(deferredData?.exerciseProgress || {});
	const workoutCalendar = $derived(deferredData?.workoutCalendar || {});
	const notableWorkouts = $derived(deferredData?.notableWorkouts || []);
	// Transform workoutsByDayOfWeek from object to array
	const workoutsByDayOfWeek = $derived(
		Object.entries(deferredData?.workoutsByDayOfWeek || {}).map(
			([day, stats]: [string, Omit<import('$lib/types/training').DayOfWeekStats, 'day'>]) => ({
				day,
				count: stats?.count || 0,
				avgVolumeLbs: stats?.avgVolumeLbs || 0,
				avgVolumeKg: stats?.avgVolumeKg || 0
			})
		)
	);
	const programs = $derived(deferredData?.programs || []);
	const milestones = $derived(deferredData?.milestones || []);
	const plateMilestones = $derived(
		deferredData?.plateMilestones || { squat: {}, bench: {}, deadlift: {}, ohp: {} }
	);
	const defaultRelativeStrengthLift = {
		best: { date: '', liftLbs: 0, liftKg: 0, bodyWeightLbs: 0, bodyWeightKg: 0, multiple: 0 },
		current: { date: '', liftLbs: 0, liftKg: 0, bodyWeightLbs: 0, bodyWeightKg: 0, multiple: 0 },
		monthlyProgression: []
	};
	const relativeStrength = $derived(
		deferredData?.relativeStrength || {
			squat: defaultRelativeStrengthLift,
			bench: defaultRelativeStrengthLift,
			deadlift: defaultRelativeStrengthLift,
			ohp: defaultRelativeStrengthLift
		}
	);
	const bodyWeight = $derived(deferredData?.bodyWeight || {});
	const polarSummary = $derived(coreData.polarSummary || null);
	const polarMonthly = $derived(deferredData?.polarMonthly || []);
</script>

<div class="dashboard">
	<!-- Skip to main content link for accessibility -->
	<a href="#main-content" class="skip-link">Skip to main content</a>

	<!-- Header -->
	<header class="dashboard-header">
		<div class="container">
			<div class="header-content">
				<div>
					<h1 id="page-title">Proof Of Work</h1>
					{#if coreData.summary?.lastWorkout}
						<p class="text-secondary">
							Strength training data through
							<time datetime={coreData.summary.lastWorkout}>{coreData.summary.lastWorkout}</time>
						</p>
					{/if}
				</div>
				<nav class="header-controls" aria-label="Settings and preferences">
					<Button
						variant="outline"
						size="sm"
						onclick={() => theme.toggle()}
						aria-label={theme.current === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}
						title={theme.current === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}
					>
						{#if theme.current === 'dark'}
							<Sun size={16} aria-hidden="true" />
							<span class="visually-hidden">Light mode</span>
						{:else}
							<Moon size={16} aria-hidden="true" />
							<span class="visually-hidden">Dark mode</span>
						{/if}
					</Button>
					<Button
						variant="outline"
						size="sm"
						onclick={() => unitSystem.toggle()}
						aria-label={`Switch to ${unitSystem.current === 'imperial' ? 'metric' : 'imperial'} units`}
						title={`Currently showing ${unitSystem.current} units. Click to switch.`}
					>
						{unitSystem.current === 'imperial' ? 'lbs → kg' : 'kg → lbs'}
					</Button>
				</nav>
			</div>
		</div>
	</header>

	<!-- Main Content -->
	<main id="main-content" class="container py-8" aria-labelledby="page-title">
		<!-- Error Banner -->
		{#if hasError}
			<Callout variant="error" icon={AlertTriangle}>
				<p>Error loading training data: {data.error}</p>
			</Callout>
		{/if}

		<!-- Hero Stats Cards -->
		<section class="mb-12" aria-label="Summary Statistics">
			<h2 class="visually-hidden">Training Summary Statistics</h2>
			<div class="stats-grid" role="list">
				<!-- Row 1: The headline numbers -->

				<!-- Total Workouts -->
				<Card
					hover
					class="stat-card"
					role="listitem"
					aria-label="Total workouts: {formatNumber(summary.totalWorkouts)}"
				>
					<div class="stat-icon" aria-hidden="true">
						<Calendar size={24} />
					</div>
					<div class="stat-content">
						<div class="stat-label">Total Workouts</div>
						<div class="stat-value">
							<AnimatedNumber
								value={summary.totalWorkouts}
								format={(v) => formatNumber(Math.round(v))}
							/>
						</div>
						<div class="stat-subtitle fun-comparison">6+ years of consistency</div>
					</div>
				</Card>

				<!-- Total Volume -->
				<Card
					hover
					class="stat-card"
					role="listitem"
					aria-label="Total volume: {formatCompactNumber(
						unitSystem.current === 'imperial'
							? summary.totalVolumeLbs
							: lbsToKg(summary.totalVolumeLbs)
					)} {unitSystem.current === 'imperial' ? 'pounds' : 'kilograms'}"
				>
					<div class="stat-icon" aria-hidden="true">
						<Dumbbell size={24} />
					</div>
					<div class="stat-content">
						<div class="stat-label">Total Volume</div>
						<div class="stat-value">
							<AnimatedNumber
								value={unitSystem.current === 'imperial'
									? summary.totalVolumeLbs
									: lbsToKg(summary.totalVolumeLbs)}
								format={(v) => formatCompactNumber(v)}
							/>
							<span class="unit-label">{unitSystem.current === 'imperial' ? 'lbs' : 'kg'}</span>
						</div>
						<div class="stat-subtitle fun-comparison">
							≈ {formatCompactNumber(Math.round(summary.totalVolumeLbs / 3000))} Honda Civics
						</div>
					</div>
				</Card>

				<!-- Powerlifting Total -->
				<Card
					hover
					class="stat-card"
					role="listitem"
					aria-label="Powerlifting total: {formatNumber(
						unitSystem.current === 'imperial'
							? powerliftingTotals.current.totalLbs
							: lbsToKg(powerliftingTotals.current.totalLbs)
					)} {unitSystem.current === 'imperial' ? 'pounds' : 'kilograms'}"
				>
					<div class="stat-icon" aria-hidden="true">
						<Trophy size={24} />
					</div>
					<div class="stat-content">
						<div class="stat-label">Powerlifting Total</div>
						<div class="stat-value">
							<AnimatedNumber
								value={unitSystem.current === 'imperial'
									? powerliftingTotals.current.totalLbs
									: lbsToKg(powerliftingTotals.current.totalLbs)}
								format={(v) => formatNumber(Math.round(v))}
							/>
							<span class="unit-label">{unitSystem.current === 'imperial' ? 'lbs' : 'kg'}</span>
						</div>
						<div class="stat-subtitle fun-comparison">1200+ club member</div>
					</div>
				</Card>

				<!-- Calories Burned -->
				{#if polarSummary?.calorieSessions}
					<Card
						hover
						class="stat-card"
						role="listitem"
						aria-label="Total calories burned: {formatCompactNumber(polarSummary.totalCalories)} kcal"
					>
						<div class="stat-icon" aria-hidden="true">
							<Flame size={24} />
						</div>
						<div class="stat-content">
							<div class="stat-label">Recorded calories</div>
							<div class="stat-value">
								{formatNumber(polarSummary.totalCalories)}
								<span class="unit-label">kcal</span>
							</div>
							<div class="stat-subtitle fun-comparison">
								across {formatNumber(polarSummary.calorieSessions)} Polar sessions
							</div>
						</div>
					</Card>
				{:else}
					<Card class="stat-card" role="listitem"><div class="stat-label">Recorded calories</div><p>No Polar data</p></Card>
				{/if}

				<!-- Row 2: Supporting texture -->

				<!-- Time Training -->
				<Card
					hover
					class="stat-card"
					role="listitem"
					aria-label="Time training: {formatNumber(summary.totalHours)} hours"
				>
					<div class="stat-icon" aria-hidden="true">
						<Clock size={24} />
					</div>
					<div class="stat-content">
						<div class="stat-label">Time Training</div>
						<div class="stat-value">
							<AnimatedNumber
								value={summary.totalHours}
								format={(v) => formatNumber(Math.round(v))}
							/>
							<span class="unit-label">hours</span>
						</div>
						<div class="stat-subtitle fun-comparison">
							{(summary.totalHours / 24).toFixed(0)}+ days straight
						</div>
					</div>
				</Card>

				<!-- Total Reps -->
				<Card
					hover
					class="stat-card"
					role="listitem"
					aria-label="Total reps: {formatCompactNumber(summary.totalReps)}"
				>
					<div class="stat-icon" aria-hidden="true">
						<Repeat size={24} />
					</div>
					<div class="stat-content">
						<div class="stat-label">Total Reps</div>
						<div class="stat-value">
							<AnimatedNumber value={summary.totalReps} format={(v) => formatCompactNumber(v)} />
						</div>
						<div class="stat-subtitle fun-comparison">
							{formatCompactNumber(summary.totalSets)} sets completed
						</div>
					</div>
				</Card>

				<!-- Bar Travel -->
				<Card
					hover
					class="stat-card"
					role="listitem"
					aria-label="Bar travel: {(unitSystem.current === 'imperial'
						? barTravel.total.miles
						: milesToKm(barTravel.total.miles)
					).toFixed(1)} {unitSystem.current === 'imperial' ? 'miles' : 'kilometers'}"
				>
					<div class="stat-icon" aria-hidden="true">
						<Route size={24} />
					</div>
					<div class="stat-content">
						<div class="stat-label">Bar Travel</div>
						<div class="stat-value">
							<AnimatedNumber
								value={unitSystem.current === 'imperial'
									? barTravel.total.miles
									: milesToKm(barTravel.total.miles)}
								format={(v) => v.toFixed(1)}
							/>
							<span class="unit-label">{unitSystem.current === 'imperial' ? 'mi' : 'km'}</span>
						</div>
						<div class="stat-subtitle fun-comparison">
							Climbed Everest {barTravel.landmarks.everestClimbs.toFixed(1)}x
						</div>
					</div>
				</Card>

				<!-- Avg Workout HR -->
				{#if polarSummary?.hrSessions}
					<Card
						hover
						class="stat-card"
						role="listitem"
						aria-label="Average workout heart rate: {polarSummary.overallAvgHr} bpm"
					>
						<div class="stat-icon" aria-hidden="true">
							<Activity size={24} />
						</div>
						<div class="stat-content">
							<div class="stat-label">Avg recorded HR</div>
							<div class="stat-value">
								{formatNumber(polarSummary.overallAvgHr)}
								<span class="unit-label">bpm</span>
							</div>
							<div class="stat-subtitle fun-comparison">
								across {formatNumber(polarSummary.hrSessions)} Polar sessions
							</div>
						</div>
					</Card>
				{:else}
					<Card class="stat-card" role="listitem"><div class="stat-label">Avg recorded HR</div><p>No Polar data</p></Card>
				{/if}
			</div>
		</section>

		<!-- Personal Records (promoted - crown jewels of lifting data) -->
		<div class="two-column-layout mb-12" aria-label="Personal Records">
			<section>
				<Card padding="lg">
					<PRTable data={allTimePRs} />
				</Card>
			</section>
			<section>
				<Card padding="lg">
					<DaysSincePR data={daysSinceLastPR} />
				</Card>
			</section>
		</div>

		<!-- Big Three + OHP Progression Chart -->
		<section class="mb-12" aria-label="Big Three and OHP Progression">
			<Card padding="lg">
				{#if deferredDataLoading}
					<div
						style="min-height: 400px; display: flex; align-items: center; justify-content: center;"
					>
						<Loading size="lg" text="Loading strength progression data..." />
					</div>
				{:else if deferredDataError}
					<ErrorComponent title="Failed to Load Chart" message={deferredDataError} />
				{:else}
					<LazyChart minHeight="400px">
						<BigThreeChart data={bigThreeE1RM} {allTimePRs} />
					</LazyChart>
				{/if}
			</Card>
		</section>

		<!-- Powerlifting Total Over Time (promoted - key progress metric) -->
		<section class="mb-12" aria-label="Powerlifting Total Progress">
			<Card padding="lg">
				{#if deferredDataLoading}
					<div
						style="min-height: 400px; display: flex; align-items: center; justify-content: center;"
					>
						<Loading size="lg" text="Loading powerlifting total data..." />
					</div>
				{:else if deferredDataError}
					<ErrorComponent title="Failed to Load Chart" message={deferredDataError} />
				{:else}
					<LazyChart minHeight="400px">
						<PowerliftingTotalChart {powerliftingTotals} bigThreeData={bigThreeE1RM} />
					</LazyChart>
				{/if}
			</Card>
		</section>

		<!-- Volume Over Time Chart -->
		<section class="mb-12" aria-label="Volume Over Time">
			<Card padding="lg">
				<LazyChart minHeight="400px">
					<VolumeChart data={volumeTimeSeries} />
				</LazyChart>
			</Card>
		</section>

		<!-- Deferred data sections -->
		{#if deferredDataLoading}
			<section class="mb-12">
				<Card padding="lg">
					<div
						style="min-height: 300px; display: flex; align-items: center; justify-content: center;"
					>
						<Loading size="lg" text="Loading additional charts and analytics..." />
					</div>
				</Card>
			</section>
		{:else if deferredDataError}
			<section class="mb-12">
				<Card padding="lg">
					<ErrorComponent title="Failed to Load Additional Data" message={deferredDataError} />
				</Card>
			</section>
		{:else}
			<!-- Calendar Heatmap -->
			<section class="mb-12" aria-label="Workout Calendar">
				<Card padding="lg">
					<LazyChart minHeight="300px">
						<CalendarHeatmap data={workoutCalendar} />
					</LazyChart>
				</Card>
			</section>

			<!-- Heart Rate Trends -->
			{#if polarMonthly.length > 0}
				<section class="mb-12" aria-label="Heart Rate Trends">
					<Card padding="lg">
						<LazyChart minHeight="400px">
							<HeartRateChart data={polarMonthly} />
						</LazyChart>
					</Card>
				</section>
			{/if}

			<!-- Workout Pattern Analysis (grouped) -->
			<div class="two-column-layout mb-12">
				<section aria-label="Workout Frequency">
					<Card padding="lg">
						<LazyChart minHeight="400px">
							<WorkoutFrequencyChart data={volumeTimeSeries} />
						</LazyChart>
					</Card>
				</section>
				<section aria-label="Day of Week Distribution">
					<Card padding="lg">
						<LazyChart minHeight="400px">
							<DayOfWeekChart data={workoutsByDayOfWeek} />
						</LazyChart>
					</Card>
				</section>
			</div>

			<!-- Exercise Distribution Chart -->
			<section class="mb-12" aria-label="Exercise Distribution">
				<Card padding="lg">
					<LazyChart minHeight="400px">
						<ExerciseDistributionChart data={exerciseProgress} />
					</LazyChart>
				</Card>
			</section>

			<!-- Training Journey (unified timeline) -->
			<section class="mb-12" aria-label="Training Journey">
				<Card padding="lg">
					<TrainingJourney {notableWorkouts} {milestones} />
				</Card>
			</section>

			<!-- Program Comparison -->
			<section class="mb-12" aria-label="Program Comparison">
				<Card padding="lg">
					<LazyChart minHeight="400px">
						<ProgramComparisonChart data={programs} />
					</LazyChart>
				</Card>
			</section>

			<!-- Plate Milestones Grid -->
			<section class="mb-12" aria-label="Plate Milestones">
				<Card padding="lg">
					<PlateMilestonesGrid data={plateMilestones} />
				</Card>
			</section>

			<!-- Fun Stats (demoted) -->
			<section class="mb-12" aria-label="Bar Travel Statistics">
				<Card padding="lg">
					<LazyChart minHeight="400px">
						<BarTravelCard data={barTravel} />
					</LazyChart>
				</Card>
			</section>

			<!-- Relative Strength (demoted - sparse bodyweight data) -->
			<section class="mb-12" aria-label="Relative Strength">
				<Card padding="lg">
					<LazyChart minHeight="400px">
						<RelativeStrengthChart {relativeStrength} />
					</LazyChart>
				</Card>
			</section>
		{/if}
	</main>
</div>

<style>
	.dashboard {
		min-height: 100vh;
		background: var(--bg-deep);
		transition: background-color var(--transition-normal);
	}

	/* Skip link for keyboard navigation */
	.skip-link {
		position: absolute;
		top: -40px;
		left: 0;
		background: var(--accent-copper);
		color: var(--text-inverse);
		padding: var(--space-2) var(--space-4);
		text-decoration: none;
		z-index: 9999;
		border-radius: 0 0 var(--radius-md) 0;
		font-weight: var(--font-weight-semibold);
		transition: top var(--transition-fast);
	}

	.skip-link:focus {
		top: 0;
		outline: 3px solid var(--accent-gold);
		outline-offset: 2px;
	}

	/* Accessibility - Visually hidden but accessible to screen readers */
	.visually-hidden {
		position: absolute;
		width: 1px;
		height: 1px;
		padding: 0;
		margin: -1px;
		overflow: hidden;
		clip: rect(0, 0, 0, 0);
		white-space: nowrap;
		border-width: 0;
	}

	.dashboard-header {
		background: var(--bg-elevated);
		border-bottom: 1px solid var(--bg-card);
		padding: var(--space-6) 0;
		position: sticky;
		top: 0;
		z-index: var(--z-sticky);
		backdrop-filter: blur(8px);
		transition:
			background-color var(--transition-normal),
			border-color var(--transition-normal);
	}

	@supports not (backdrop-filter: blur(8px)) {
		.dashboard-header {
			background: var(--bg-elevated);
		}
	}

	.header-content {
		display: flex;
		justify-content: space-between;
		align-items: center;
		gap: var(--space-4);
	}

	.header-controls {
		display: flex;
		gap: var(--space-2);
	}

	.stats-grid {
		display: grid;
		grid-template-columns: repeat(4, 1fr);
		gap: var(--space-4);
	}

	:global(.stat-card) {
		padding: var(--space-5);
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
		position: relative;
		overflow: hidden;
		animation: fadeInUp 0.6s ease-out backwards;
		transition:
			transform var(--transition-normal),
			box-shadow var(--transition-normal);
	}

	:global(.stat-card:focus-within) {
		outline: 3px solid var(--accent-copper);
		outline-offset: 2px;
	}

	/* Staggered animation for stat cards */
	:global(.stat-card:nth-child(1)) {
		animation-delay: 0.1s;
	}
	:global(.stat-card:nth-child(2)) {
		animation-delay: 0.2s;
	}
	:global(.stat-card:nth-child(3)) {
		animation-delay: 0.3s;
	}
	:global(.stat-card:nth-child(4)) {
		animation-delay: 0.4s;
	}
	:global(.stat-card:nth-child(5)) {
		animation-delay: 0.5s;
	}
	:global(.stat-card:nth-child(6)) {
		animation-delay: 0.6s;
	}

	:global(.stat-card:nth-child(7)) {
		animation-delay: 0.7s;
	}

	:global(.stat-card:nth-child(8)) {
		animation-delay: 0.8s;
	}

	@keyframes fadeInUp {
		from {
			opacity: 0;
			transform: translateY(20px);
		}
		to {
			opacity: 1;
			transform: translateY(0);
		}
	}

	:global(.stat-card::before) {
		content: '';
		position: absolute;
		top: 0;
		left: 0;
		right: 0;
		height: 3px;
		background: linear-gradient(90deg, var(--accent-copper), var(--accent-gold));
		opacity: 0;
		transition: opacity var(--transition-normal);
	}

	:global(.stat-card:hover::before) {
		opacity: 1;
	}

	:global(.stat-card:hover) {
		transform: translateY(-2px);
		transition: transform var(--transition-normal);
	}

	.stat-icon {
		color: var(--accent-copper);
		width: fit-content;
	}

	.stat-content {
		flex: 1;
	}

	.stat-label {
		font-family: 'Source Sans 3', sans-serif;
		font-size: 0.875rem;
		color: var(--text-muted);
		margin-bottom: var(--space-2);
		text-transform: uppercase;
		letter-spacing: 0.05em;
	}

	.stat-value {
		font-family: 'JetBrains Mono', monospace;
		font-size: 2.5rem;
		font-weight: bold;
		color: var(--text-primary);
		line-height: 1;
		margin-bottom: var(--space-2);
	}

	.unit-label {
		font-size: 1rem;
		color: var(--text-muted);
		font-weight: normal;
	}

	.stat-subtitle {
		font-family: 'Source Sans 3', sans-serif;
		font-size: 0.75rem;
		color: var(--text-secondary);
	}

	.stat-subtitle.fun-comparison {
		font-style: italic;
		color: var(--accent-copper);
	}

	/* Reduced motion preferences */
	@media (prefers-reduced-motion: reduce) {
		:global(.stat-card),
		:global(.stat-card:hover),
		*,
		*::before,
		*::after {
			animation-duration: 0.01ms !important;
			animation-iteration-count: 1 !important;
			transition-duration: 0.01ms !important;
		}

		.skip-link {
			transition: none;
		}
	}

	/* Responsive adjustments */
	@media (max-width: 1024px) {
		.stats-grid {
			grid-template-columns: repeat(2, 1fr);
		}
	}

	@media (max-width: 768px) {
		.header-content {
			flex-direction: column;
			align-items: stretch;
			text-align: center;
			gap: var(--space-3);
		}

		.header-controls {
			justify-content: center;
			flex-wrap: wrap;
		}

		.stats-grid {
			gap: var(--space-3);
		}

		.stat-value {
			font-size: 2rem;
		}

		.dashboard-header {
			padding: var(--space-4) 0;
		}

		h1 {
			font-size: var(--text-4xl);
		}
	}

	@media (max-width: 480px) {
		.stats-grid {
			grid-template-columns: 1fr;
		}

		.stat-value {
			font-size: 1.75rem;
		}

		h1 {
			font-size: var(--text-3xl);
		}
	}

	/* High contrast mode support */
	@media (prefers-contrast: high) {
		:global(.stat-card) {
			border: 2px solid var(--border-strong);
		}

		.skip-link:focus {
			outline-width: 4px;
		}
	}

	/* Two-column layout for Phase 4 sections */
	.two-column-layout {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(400px, 1fr));
		gap: var(--space-6);
	}

	@media (max-width: 900px) {
		.two-column-layout {
			grid-template-columns: 1fr;
		}
	}

	@keyframes slideDown {
		from {
			opacity: 0;
			transform: translateY(-10px);
		}
		to {
			opacity: 1;
			transform: translateY(0);
		}
	}
</style>
