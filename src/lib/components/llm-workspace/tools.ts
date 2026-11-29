// What the web UI knows about our MCP servers (mcp-servers/), by server id.
// Servers and tools that are not listed here still work, they only lack these texts.
import { pick, type LocalText } from './text';

type ToolTexts = { running: LocalText; done: LocalText; failed: LocalText };
type ServerTexts = { icon: string; examples: LocalText[]; tools: Record<string, ToolTexts> };

const both = (en: string, el: string): LocalText => ({ en, el });
const tool = (running: LocalText, done: LocalText, failed: LocalText): ToolTexts => ({
	running,
	done,
	failed
});

// The NASA tools all look something up.
const nasaTool = (en: string, el: string): ToolTexts =>
	tool(
		both(`Asking NASA for ${en}`, `Ρωτάω τη NASA για ${el}`),
		both(`Asked NASA for ${en}`, `Ρώτησα τη NASA για ${el}`),
		both(`NASA had no answer for ${en}`, `Η NASA δεν απάντησε για ${el}`)
	);

const SERVERS: Record<string, ServerTexts> = {
	spotify: {
		icon: '🎵',
		examples: [
			both('Play Billie Jean', 'Παίξε το Billie Jean'),
			both('Skip this song', 'Επόμενο τραγούδι')
		],
		tools: {
			open_spotify: tool(
				both('Opening Spotify', 'Άνοιγμα του Spotify'),
				both('Opened Spotify', 'Άνοιξε το Spotify'),
				both('Could not open Spotify', 'Δεν άνοιξε το Spotify')
			),
			close_spotify: tool(
				both('Closing Spotify', 'Κλείσιμο του Spotify'),
				both('Closed Spotify', 'Έκλεισε το Spotify'),
				both('Could not close Spotify', 'Δεν έκλεισε το Spotify')
			),
			restart_spotify: tool(
				both('Restarting Spotify', 'Επανεκκίνηση του Spotify'),
				both('Restarted Spotify', 'Έγινε επανεκκίνηση του Spotify'),
				both('Could not restart Spotify', 'Δεν έγινε επανεκκίνηση του Spotify')
			),
			playback: tool(
				both('Controlling the music', 'Έλεγχος της μουσικής'),
				both('Controlled the music', 'Έγινε έλεγχος της μουσικής'),
				both('Could not control the music', 'Δεν έγινε έλεγχος της μουσικής')
			),
			search_music: tool(
				both('Searching for music', 'Αναζήτηση μουσικής'),
				both('Searched for music', 'Έγινε αναζήτηση μουσικής'),
				both('Could not search for music', 'Δεν έγινε αναζήτηση μουσικής')
			),
			play_music: tool(
				both('Starting the music', 'Έναρξη της μουσικής'),
				both('Started the music', 'Ξεκίνησε η μουσική'),
				both('Could not start the music', 'Δεν ξεκίνησε η μουσική')
			),
			now_playing: tool(
				both('Checking what is playing', 'Έλεγχος τι παίζει'),
				both('Checked what is playing', 'Ελέγχθηκε τι παίζει'),
				both('Could not check what is playing', 'Δεν ελέγχθηκε τι παίζει')
			)
		}
	},
	notifications: {
		icon: '⏰',
		examples: [
			both('Remind me in 20 minutes to stretch', 'Θύμισέ μου σε 20 λεπτά να σηκωθώ'),
			both('What reminders do I have?', 'Τι υπενθυμίσεις έχω;')
		],
		tools: {
			notify: tool(
				both('Sending a notification', 'Αποστολή ειδοποίησης'),
				both('Sent a notification', 'Στάλθηκε ειδοποίηση'),
				both('Could not send the notification', 'Δεν στάλθηκε η ειδοποίηση')
			),
			set_reminder: tool(
				both('Setting a reminder', 'Ορισμός υπενθύμισης'),
				both('Set a reminder', 'Ορίστηκε υπενθύμιση'),
				both('Could not set the reminder', 'Δεν ορίστηκε η υπενθύμιση')
			),
			list_reminders: tool(
				both('Reading the reminders', 'Ανάγνωση υπενθυμίσεων'),
				both('Read the reminders', 'Διαβάστηκαν οι υπενθυμίσεις'),
				both('Could not read the reminders', 'Δεν διαβάστηκαν οι υπενθυμίσεις')
			),
			cancel_reminder: tool(
				both('Cancelling the reminder', 'Ακύρωση υπενθύμισης'),
				both('Cancelled the reminder', 'Ακυρώθηκε η υπενθύμιση'),
				both('Could not cancel the reminder', 'Δεν ακυρώθηκε η υπενθύμιση')
			)
		}
	},
	'pc-specs': {
		icon: '💻',
		examples: [
			both('How much RAM do I have?', 'Πόση RAM έχω;'),
			both('How is my battery?', 'Πώς είναι η μπαταρία μου;')
		],
		tools: {
			get_pc_specs: tool(
				both('Reading the PC specs', 'Ανάγνωση χαρακτηριστικών υπολογιστή'),
				both('Read the PC specs', 'Διαβάστηκαν τα χαρακτηριστικά'),
				both('Could not read the PC specs', 'Δεν διαβάστηκαν τα χαρακτηριστικά')
			)
		}
	},
	weather: {
		icon: '🌦️',
		examples: [
			both('Will it rain tomorrow in Athens?', 'Θα βρέξει αύριο στην Αθήνα;'),
			both('What is the weather in Patras?', 'Τι καιρό κάνει στην Πάτρα;')
		],
		tools: {
			get_weather: tool(
				both('Checking the weather', 'Έλεγχος καιρού'),
				both('Checked the weather', 'Ελέγχθηκε ο καιρός'),
				both('Could not check the weather', 'Δεν ελέγχθηκε ο καιρός')
			)
		}
	},
	'file-finder': {
		icon: '🔎',
		examples: [
			both('Where did I save my CV?', 'Πού έχω αποθηκεύσει το CV μου;'),
			both('Which PDF is from last week?', 'Ποιο PDF είναι από την περασμένη εβδομάδα;')
		],
		tools: {
			find_file: tool(
				both('Searching the files', 'Αναζήτηση στα αρχεία'),
				both('Searched the files', 'Έγινε αναζήτηση στα αρχεία'),
				both('Could not search the files', 'Δεν έγινε αναζήτηση στα αρχεία')
			)
		}
	},
	email: {
		icon: '✉️',
		examples: [both("Write to George that I'm late", 'Γράψε στον Γιώργο ότι θα αργήσω')],
		tools: {
			draft_email: tool(
				both('Writing the email draft', 'Σύνταξη προσχεδίου email'),
				both('Email draft', 'Προσχέδιο email'),
				both('Could not write the email draft', 'Δεν γράφτηκε το προσχέδιο email')
			)
		}
	},
	focus: {
		icon: '🎯',
		examples: [
			both('Focus for 25 minutes with jazz', 'Συγκέντρωση για 25 λεπτά με τζαζ'),
			both('How much focus time is left?', 'Πόση ώρα συγκέντρωσης μένει;')
		],
		tools: {
			start_focus: tool(
				both('Starting the focus session', 'Έναρξη συγκέντρωσης'),
				both('Started the focus session', 'Ξεκίνησε η συγκέντρωση'),
				both('Could not start the focus session', 'Δεν ξεκίνησε η συγκέντρωση')
			),
			focus_status: tool(
				both('Checking the focus session', 'Έλεγχος συγκέντρωσης'),
				both('Checked the focus session', 'Ελέγχθηκε η συγκέντρωση'),
				both('Could not check the focus session', 'Δεν ελέγχθηκε η συγκέντρωση')
			),
			stop_focus: tool(
				both('Stopping the focus session', 'Διακοπή συγκέντρωσης'),
				both('Stopped the focus session', 'Σταμάτησε η συγκέντρωση'),
				both('Could not stop the focus session', 'Δεν σταμάτησε η συγκέντρωση')
			)
		}
	},
	'media-control': {
		icon: '🔊',
		examples: [
			both('Set the volume to 30%', 'Βάλε την ένταση στο 30%'),
			both('Pause the video', 'Σταμάτα το βίντεο'),
			both('Find a video about RAG', 'Βρες ένα βίντεο για RAG')
		],
		tools: {
			now_playing: tool(
				both('Checking what is playing', 'Έλεγχος τι παίζει'),
				both('Checked what is playing', 'Ελέγχθηκε τι παίζει'),
				both('Could not check what is playing', 'Δεν ελέγχθηκε τι παίζει')
			),
			set_volume: tool(
				both('Changing the volume', 'Αλλαγή έντασης'),
				both('Changed the volume', 'Άλλαξε η ένταση'),
				both('Could not change the volume', 'Δεν άλλαξε η ένταση')
			),
			media: tool(
				both('Controlling the media', 'Έλεγχος αναπαραγωγής'),
				both('Controlled the media', 'Έγινε έλεγχος αναπαραγωγής'),
				both('Could not control the media', 'Δεν έγινε έλεγχος αναπαραγωγής')
			),
			search_youtube: tool(
				both('Opening YouTube results', 'Άνοιγμα αποτελεσμάτων YouTube'),
				both('Opened YouTube results', 'Άνοιξαν αποτελέσματα YouTube'),
				both('Could not open YouTube', 'Δεν άνοιξε το YouTube')
			),
			lock_pc: tool(
				both('Locking the computer', 'Κλείδωμα υπολογιστή'),
				both('Locked the computer', 'Κλειδώθηκε ο υπολογιστής'),
				both('Could not lock the computer', 'Δεν κλειδώθηκε ο υπολογιστής')
			)
		}
	},
	nasa: {
		icon: '🚀',
		examples: [
			both(
				'Which asteroids pass near Earth today?',
				'Ποιοι αστεροειδείς περνούν σήμερα κοντά στη Γη;'
			),
			both('Show me Earth from space', 'Δείξε μου τη Γη από το διάστημα'),
			both('Show me the newest photos from Mars', 'Δείξε μου τις νεότερες φωτογραφίες από τον Άρη')
		],
		tools: {
			get_astronomy_picture_of_day: nasaTool('the picture of the day', 'την εικόνα της ημέρας'),
			get_asteroids_feed: nasaTool('the asteroids near Earth', 'τους κοντινούς αστεροειδείς'),
			get_asteroid_lookup: nasaTool('the asteroid', 'τον αστεροειδή'),
			browse_asteroids: nasaTool('the asteroid catalogue', 'τον κατάλογο αστεροειδών'),
			get_coronal_mass_ejection: nasaTool(
				'coronal mass ejections',
				'τις στεμματικές εκτινάξεις μάζας'
			),
			get_geomagnetic_storm: nasaTool('geomagnetic storms', 'τις γεωμαγνητικές καταιγίδες'),
			get_solar_flare: nasaTool('solar flares', 'τις ηλιακές εκλάμψεις'),
			get_solar_energetic_particle: nasaTool('solar particles', 'τα ηλιακά σωματίδια'),
			get_magnetopause_crossing: nasaTool(
				'magnetopause crossings',
				'τις διελεύσεις της μαγνητόπαυσης'
			),
			get_radiation_belt_enhancement: nasaTool('the radiation belt', 'τη ζώνη ακτινοβολίας'),
			get_high_speed_stream: nasaTool('the solar wind', 'τον ηλιακό άνεμο'),
			get_wsa_enlil_simulation: nasaTool(
				'solar wind simulations',
				'τις προσομοιώσεις ηλιακού ανέμου'
			),
			get_notifications: nasaTool('space weather', 'τον διαστημικό καιρό'),
			get_earth_imagery: nasaTool('a satellite picture', 'μια δορυφορική εικόνα'),
			get_earth_assets: nasaTool('satellite picture dates', 'τις διαθέσιμες δορυφορικές εικόνες'),
			get_epic_imagery: nasaTool('photos of Earth', 'φωτογραφίες της Γης'),
			get_epic_imagery_by_date: nasaTool('photos of Earth', 'φωτογραφίες της Γης'),
			get_epic_dates: nasaTool('Earth photo dates', 'τις ημερομηνίες φωτογραφιών της Γης'),
			get_exoplanet_data: nasaTool('exoplanets', 'τους εξωπλανήτες'),
			get_mars_rover_photos: nasaTool('Mars photos', 'φωτογραφίες από τον Άρη'),
			get_mars_rover_manifest: nasaTool('the Mars mission', 'την αποστολή στον Άρη')
		}
	}
};

const PREFIX = 'server:mcp:';

/** 'server:mcp:focus' -> 'focus'; null for tools that are not an MCP server. */
export const mcpServerId = (toolId: string): string | null =>
	toolId.startsWith(PREFIX) ? toolId.slice(PREFIX.length) : null;

export const serverIcon = (serverId: string): string => SERVERS[serverId]?.icon ?? '🧩';

export const serverExamples = (serverId: string, language: string | undefined): string[] =>
	(SERVERS[serverId]?.examples ?? []).map((example) => pick(example, language));

/** Readable text for a call of one of our tools, which the chat knows as '<server id>_<tool>'. */
export const ownToolLabel = (
	name: string,
	done: boolean,
	failed: boolean,
	language: string | undefined
): string => {
	for (const [id, server] of Object.entries(SERVERS)) {
		const texts = name.startsWith(id + '_') ? server.tools[name.slice(id.length + 1)] : undefined;
		if (texts) return pick(failed ? texts.failed : done ? texts.done : texts.running, language);
	}
	return '';
};
