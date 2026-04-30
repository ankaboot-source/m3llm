// m3llm Tailwind Config - Based on Claude.ai Design System
// Color Palette: Coffee/Mocha tones with Harmattan font

import type { Config } from 'tailwindcss'

export default {
	content: ['./src/**/*.{html,js,svelte,ts}'],

	theme: {
		extend: {
			// ===== COLORS - Coffee/Mocha Palette =====
			colors: {
				// Base colors
				m3llm: {
					DEFAULT: '#3D2B20',
					dark: '#3D2B20',
					50: '#FFF8ED',
					100: '#F5EFE6',
					200: '#EBE4DA',
					300: '#D4C4B4',
					400: '#C4B4A4',
					500: '#B4A494',
					600: '#8A7A6A',
					700: '#6A5A4A',
					800: '#5A4A3A',
					900: '#4A3A30',
					950: '#3D2B20',
				},
				// Semantic colors
				darkCoffee: '#3D2B20',
				deepMocha: '#4A3A30',
				paleOak: '#D4C4B4',
				softLimen: '#EBE4DA',
				limen: '#F5EFE6',
				floralWhite: '#FFF8ED',
				darkRed: '#720603',
			},
			// ===== SPACING =====
			spacing: {
				'0': '0px',
				'0.5': '2px',
				'1': '4px',
				'1.5': '6px',
				'2': '8px',
				'2.5': '10px',
				'3': '12px',
				'3.5': '14px',
				'4': '16px',
				'5': '20px',
				'6': '24px',
				'7': '28px',
				'8': '32px',
				'9': '36px',
				'10': '40px',
				'11': '44px',
				'12': '48px',
				'14': '56px',
				'16': '64px',
				'20': '80px',
				'24': '96px',
			},
			// ===== BORDER RADIUS =====
			borderRadius: {
				'none': '0px',
				'sm': '2px',
				DEFAULT: '4px',
				'md': '6px',
				'lg': '8px',
				'xl': '12px',
				'2xl': '16px',
				'3xl': '24px',
				'full': '9999px',
			},
			// ===== FONT FAMILY =====
			fontFamily: {
				harmattan: ['Harmattan', 'Vazirmatn', 'system-ui', 'sans-serif'],
				sans: ['Harmattan', 'Vazirmatn', 'system-ui', 'sans-serif'],
				serif: ['InstrumentSerif', 'Georgia', 'serif'],
				mono: ['JetBrains Mono', 'Fira Code', 'ui-monospace', 'monospace'],
			},
			// ===== FONT SIZE =====
			fontSize: {
				'xs': ['0.75rem', { lineHeight: '1rem' }],
				'sm': ['0.875rem', { lineHeight: '1.25rem' }],
				DEFAULT: ['1rem', { lineHeight: '1.5rem' }],
				'lg': ['1.125rem', { lineHeight: '1.75rem' }],
				'xl': ['1.25rem', { lineHeight: '1.75rem' }],
				'2xl': ['1.5rem', { lineHeight: '2rem' }],
				'3xl': ['1.875rem', { lineHeight: '2.25rem' }],
				'4xl': ['2.25rem', { lineHeight: '2.5rem' }],
				'5xl': ['3rem', { lineHeight: '1' }],
			},
			// ===== FONT WEIGHT =====
			fontWeight: {
				'normal': '400',
				'medium': '500',
				'semibold': '600',
				'bold': '700',
			},
			// ===== LINE HEIGHT =====
			lineHeight: {
				'none': '1',
				'tight': '1.25',
				'snug': '1.375',
				'normal': '1.5',
				'relaxed': '1.625',
				'loose': '2',
			},
			// ===== LETTER SPACING =====
			letterSpacing: {
				'tighter': '-0.05em',
				'tight': '-0.025em',
				'normal': '0',
				'wide': '0.025em',
				'wider': '0.05em',
			},
			// ===== SHADOW =====
			boxShadow: {
				'sm': '0 1px 2px 0 rgb(61 43 32 / 0.05)',
				DEFAULT: '0 1px 3px 0 rgb(61 43 32 / 0.1), 0 1px 2px -1px rgb(61 43 32 / 0.1)',
				'md': '0 4px 6px -1px rgb(61 43 32 / 0.1), 0 2px 4px -2px rgb(61 43 32 / 0.1)',
				'lg': '0 10px 15px -3px rgb(61 43 32 / 0.1), 0 4px 6px -4px rgb(61 43 32 / 0.1)',
				'xl': '0 20px 25px -5px rgb(61 43 32 / 0.1), 0 8px 10px -6px rgb(61 43 32 / 0.1)',
				'2xl': '0 25px 50px -12px rgb(61 43 32 / 0.25)',
			},
			// ===== Z-INDEX =====
			zIndex: {
				'0': '0',
				'10': '10',
				'20': '20',
				'30': '30',
				'40': '40',
				'50': '50',
				'dropdown': '50',
				'sticky': '60',
				'modal': '70',
				'popover': '80',
				'tooltip': '90',
				'toast': '100',
			},
			// ===== TRANSITION TIMING FUNCTION =====
			transitionTimingFunction: {
				'out': 'cubic-bezier(0, 0, 0.2, 1)',
				'in-out': 'cubic-bezier(0.4, 0, 0.2, 1)',
				'in': 'cubic-bezier(0.4, 0, 1, 1)',
			},
			// ===== TRANSITION DURATIONS =====
			transitionDuration: {
				'75': '75ms',
				'100': '100ms',
				'150': '150ms',
				'200': '200ms',
				'300': '300ms',
				'500': '500ms',
				'700': '700ms',
			},
			// ===== SCREENS =====
			screens: {
				'sm': '640px',
				'md': '768px',
				'lg': '1024px',
				'xl': '1280px',
				'2xl': '1536px',
			},
			// ===== MAX WIDTH =====
			maxWidth: {
				'sm': '24rem',
				'md': '28rem',
				'lg': '32rem',
				'xl': '36rem',
				'2xl': '42rem',
				'3xl': '48rem',
				'4xl': '56rem',
				'5xl': '64rem',
				'prose': '65ch',
			},
			// ===== HEIGHT =====
			height: {
				'auto': 'auto',
				'full': '100%',
				'screen': '100vh',
				'svh': '100svh',
				'dvh': '100dvh',
			},
			// ===== WIDTH =====
			width: {
				'auto': 'auto',
				'full': '100%',
				'screen': '100vw',
			},
			// ===== MIN HEIGHT =====
			minHeight: {
				'0': '0px',
				'full': '100%',
				'screen': '100vh',
			},
			// ===== MIN WIDTH =====
			minWidth: {
				'0': '0px',
				'full': '100%',
			},
			// ===== OPACITY =====
			opacity: {
				'0': '0',
				'5': '0.05',
				'10': '0.1',
				'20': '0.2',
				'25': '0.25',
				'30': '0.3',
				'40': '0.4',
				'50': '0.5',
				'60': '0.6',
				'70': '0.7',
				'75': '0.75',
				'80': '0.8',
				'90': '0.9',
				'95': '0.95',
				'100': '1',
			},
		},
	},
	// ===== DARK MODE =====
	darkMode: 'class',

	// ===== PLUGINS =====
	plugins: [],
} satisfies Config