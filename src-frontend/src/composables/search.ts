import {
  onBeforeMount,
  onBeforeUnmount,
  toValue,
  type MaybeRefOrGetter,
} from 'vue';

// Anything with a focus() method: a QInput component ref or a plain element.
export interface Focusable {
  focus: () => void;
}

export type SearchTarget = MaybeRefOrGetter<Focusable | null | undefined>;

type ShortcutEvent = Pick<
  KeyboardEvent,
  'ctrlKey' | 'metaKey' | 'altKey' | 'shiftKey' | 'key' | 'target'
>;

/**
 * Whether a keydown is Ctrl/Cmd+F that should jump to the page's search box
 * rather than open the browser's find bar. Typing in any text field still gets
 * native find. Matches the member list's own handler (MembersList.vue).
 */
export function shouldFocusSearch(event: ShortcutEvent): boolean {
  if (!(event.ctrlKey || event.metaKey) || event.altKey || event.shiftKey) {
    return false;
  }
  // Caps Lock reports 'F' even with shift up. Autofill can fire keydown with
  // no key at all.
  if (event.key?.toLowerCase() !== 'f') return false;

  const target = event.target as HTMLElement | null;
  const tag = target?.tagName?.toLowerCase();
  return !(tag === 'input' || tag === 'textarea' || target?.isContentEditable);
}

/**
 * Whether `box` sits behind an open modal dialog that it is not part of.
 * Quasar renders each open modal into <body> as `.q-dialog--modal`, newest
 * last, so only the last one is on top.
 */
export function isBehindModal(box: Node, root: ParentNode = document): boolean {
  const modals = root.querySelectorAll('.q-dialog--modal');
  const top = modals[modals.length - 1];
  return top !== undefined && !top.contains(box);
}

// A QInput ref is a component instance; its element is $el.
function nodeOf(input: Focusable): Node {
  return ((input as { $el?: Node }).$el ?? input) as Node;
}

// Mounted users of useCtrlF, oldest first. Only the newest decides, so a
// dialog opened over a list owns the shortcut while it is open, and an empty
// slot there (its search box is on another tab) leaves the browser's find bar
// alone rather than reaching for the list behind it. Nor does a box behind
// some other modal, such as an add or confirm dialog, take the shortcut.
const searchTargets: SearchTarget[] = [];

function onKeydown(event: KeyboardEvent) {
  if (!shouldFocusSearch(event)) return;
  const input = toValue(searchTargets[searchTargets.length - 1]);
  if (!input || isBehindModal(nodeOf(input))) return;
  event.preventDefault();
  input.focus();
}

/**
 * Ctrl/Cmd+F focuses `target`, the component's search box, while the
 * component is mounted. Call it from setup() and bind the returned-from-setup
 * ref with `ref="..."`, or pass a getter when the box moves between elements.
 */
export function useCtrlF(target: SearchTarget): void {
  // Before mount, not on it: a parent's hook runs before its children's here,
  // so a nested user (a dialog in a list's template) still ends up newest.
  onBeforeMount(() => {
    searchTargets.push(target);
    // A no-op when it is already listening: the same function is only added once.
    window.addEventListener('keydown', onKeydown);
  });
  onBeforeUnmount(() => {
    const index = searchTargets.lastIndexOf(target);
    if (index !== -1) searchTargets.splice(index, 1);
    if (searchTargets.length === 0) {
      window.removeEventListener('keydown', onKeydown);
    }
  });
}
