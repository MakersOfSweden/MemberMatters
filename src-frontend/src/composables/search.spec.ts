import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ref } from 'vue';

// useCtrlF only registers lifecycle hooks; capture them so the spec can mount
// and unmount "components" by hand in Vitest's node environment.
const hooks = vi.hoisted(() => ({
  mounted: [] as Array<() => void>,
  unmounted: [] as Array<() => void>,
}));

vi.mock('vue', async (importOriginal) => ({
  ...(await importOriginal<typeof import('vue')>()),
  onBeforeMount: (fn: () => void) => hooks.mounted.push(fn),
  onBeforeUnmount: (fn: () => void) => hooks.unmounted.push(fn),
}));

type SearchModule = typeof import('./search');

function keydown(init: Partial<KeyboardEvent> = {}) {
  return Object.assign(new Event('keydown', { cancelable: true }), {
    ctrlKey: true,
    metaKey: false,
    altKey: false,
    shiftKey: false,
    key: 'f',
    ...init,
  }) as unknown as KeyboardEvent;
}

function input() {
  return { focus: vi.fn() };
}

// Stands in for an open `.q-dialog--modal` that holds the given nodes.
function modal(...inside: object[]) {
  return { contains: (node: object) => inside.includes(node) };
}

function rootWith(...modals: object[]) {
  return { querySelectorAll: () => modals } as unknown as ParentNode;
}

describe('shouldFocusSearch', () => {
  let shouldFocusSearch: SearchModule['shouldFocusSearch'];

  beforeEach(async () => {
    ({ shouldFocusSearch } = await import('./search'));
  });

  const event = (init: Partial<KeyboardEvent> = {}) => ({
    ctrlKey: true,
    metaKey: false,
    altKey: false,
    shiftKey: false,
    key: 'f',
    target: null,
    ...init,
  });

  it('takes Ctrl+F and Cmd+F', () => {
    expect(shouldFocusSearch(event())).toBe(true);
    expect(shouldFocusSearch(event({ ctrlKey: false, metaKey: true }))).toBe(
      true
    );
  });

  it('takes an upper-case F from Caps Lock', () => {
    expect(shouldFocusSearch(event({ key: 'F' }))).toBe(true);
  });

  it('ignores F without Ctrl or Cmd', () => {
    expect(shouldFocusSearch(event({ ctrlKey: false }))).toBe(false);
  });

  it('ignores other keys, and keydowns with no key', () => {
    expect(shouldFocusSearch(event({ key: 'g' }))).toBe(false);
    expect(
      shouldFocusSearch(event({ key: undefined as unknown as string }))
    ).toBe(false);
  });

  it('leaves Shift and Alt combinations to the browser', () => {
    expect(shouldFocusSearch(event({ shiftKey: true }))).toBe(false);
    expect(shouldFocusSearch(event({ altKey: true }))).toBe(false);
  });

  it('leaves native find to someone already typing in a field', () => {
    const typingIn = (target: object) =>
      shouldFocusSearch(event({ target: target as EventTarget }));

    expect(typingIn({ tagName: 'INPUT' })).toBe(false);
    expect(typingIn({ tagName: 'TEXTAREA' })).toBe(false);
    expect(typingIn({ tagName: 'DIV', isContentEditable: true })).toBe(false);
    expect(typingIn({ tagName: 'BUTTON', isContentEditable: false })).toBe(
      true
    );
  });
});

describe('isBehindModal', () => {
  let isBehindModal: SearchModule['isBehindModal'];

  beforeEach(async () => {
    ({ isBehindModal } = await import('./search'));
  });

  const box = {} as Node;

  it('is false with no modal open', () => {
    expect(isBehindModal(box, rootWith())).toBe(false);
  });

  it('is false for a box inside the open modal', () => {
    expect(isBehindModal(box, rootWith(modal(box)))).toBe(false);
  });

  it('is true for a box behind the open modal', () => {
    expect(isBehindModal(box, rootWith(modal()))).toBe(true);
  });

  it('only counts the topmost of stacked modals', () => {
    expect(isBehindModal(box, rootWith(modal(), modal(box)))).toBe(false);
    expect(isBehindModal(box, rootWith(modal(box), modal()))).toBe(true);
  });
});

describe('useCtrlF', () => {
  let useCtrlF: SearchModule['useCtrlF'];
  let win: EventTarget;
  let openModals: object[];

  // Run setup() for one component, then mount it; returns its unmount.
  function mount(target: Parameters<SearchModule['useCtrlF']>[0]) {
    hooks.mounted.length = 0;
    hooks.unmounted.length = 0;
    useCtrlF(target);
    const [onBeforeMount] = hooks.mounted;
    const [onBeforeUnmount] = hooks.unmounted;
    onBeforeMount();
    return onBeforeUnmount;
  }

  function press(init?: Partial<KeyboardEvent>) {
    const event = keydown(init);
    win.dispatchEvent(event);
    return event;
  }

  beforeEach(async () => {
    // Each test starts with no mounted users.
    vi.resetModules();
    ({ useCtrlF } = await import('./search'));
    win = new EventTarget();
    vi.stubGlobal('window', win);
    openModals = [];
    vi.stubGlobal('document', { querySelectorAll: () => openModals });
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('registers nothing until the component mounts', () => {
    const search = input();
    useCtrlF(() => search);

    expect(press().defaultPrevented).toBe(false);
    expect(search.focus).not.toHaveBeenCalled();
  });

  it('focuses the search box instead of opening the find bar', () => {
    const search = input();
    mount(() => search);

    expect(press().defaultPrevented).toBe(true);
    expect(search.focus).toHaveBeenCalledOnce();
  });

  it('accepts a template ref', () => {
    const search = input();
    mount(ref(search));

    press();
    expect(search.focus).toHaveBeenCalledOnce();
  });

  it('leaves other keys alone', () => {
    const search = input();
    mount(() => search);

    expect(press({ key: 'g' }).defaultPrevented).toBe(false);
    expect(search.focus).not.toHaveBeenCalled();
  });

  it('lets the find bar open when the search box is not rendered', () => {
    mount(() => null);

    expect(press().defaultPrevented).toBe(false);
  });

  it('stops listening once the component unmounts', () => {
    const search = input();
    const unmount = mount(() => search);
    unmount();

    expect(press().defaultPrevented).toBe(false);
    expect(search.focus).not.toHaveBeenCalled();
  });

  it('gives the shortcut to the newest component, such as a dialog', () => {
    const list = input();
    const dialog = input();
    mount(() => list);
    const closeDialog = mount(() => dialog);

    press();
    expect(dialog.focus).toHaveBeenCalledOnce();
    expect(list.focus).not.toHaveBeenCalled();

    closeDialog();
    press();
    expect(list.focus).toHaveBeenCalledOnce();
  });

  it('does not reach past a newer component whose box is hidden', () => {
    const list = input();
    mount(() => list);
    mount(() => null);

    expect(press().defaultPrevented).toBe(false);
    expect(list.focus).not.toHaveBeenCalled();
  });

  it('leaves the find bar alone while a modal covers the box', () => {
    const search = input();
    mount(() => search);
    openModals.push(modal());

    expect(press().defaultPrevented).toBe(false);
    expect(search.focus).not.toHaveBeenCalled();
  });

  it('focuses a box inside the open modal, through its $el', () => {
    const el = {};
    const search = { focus: vi.fn(), $el: el };
    mount(() => search);
    openModals.push(modal(el));

    expect(press().defaultPrevented).toBe(true);
    expect(search.focus).toHaveBeenCalledOnce();
  });

  it('keeps listening while another component is still mounted', () => {
    const first = input();
    const second = input();
    const unmountFirst = mount(() => first);
    mount(() => second);

    unmountFirst();
    press();
    expect(second.focus).toHaveBeenCalledOnce();
    expect(first.focus).not.toHaveBeenCalled();
  });

  it('does not unregister anyone else on a stray unmount', () => {
    const search = input();
    mount(() => search);
    const stray = mount(() => null);
    stray();
    stray();

    press();
    expect(search.focus).toHaveBeenCalledOnce();
  });
});
