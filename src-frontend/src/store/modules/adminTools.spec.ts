import { describe, expect, it, vi } from 'vitest';

vi.mock('boot/i18n', () => ({ i18n: {} }));
vi.mock('boot/axios', () => ({ api: {} }));

import adminTools from './adminTools';

const { mutations } = adminTools;

function pagedState() {
  return {
    membersPagination: {
      sortBy: 'name',
      descending: true,
      page: 4,
      rowsPerPage: 10,
    },
    signupPagination: {
      sortBy: 'registered',
      descending: false,
      page: 3,
      rowsPerPage: 15,
    },
  };
}

describe('adminTools members page filters', () => {
  it('sends both tabs back to page 1 on a new search', () => {
    const state = pagedState();
    mutations.setMembersFilter(state, 'jo');

    expect(state.membersPagination).toEqual({
      sortBy: 'name',
      descending: true,
      page: 1,
      rowsPerPage: 10,
    });
    expect(state.signupPagination.page).toBe(1);
  });

  it('sends only the members tab back on a state filter change', () => {
    const state = pagedState();
    mutations.setMembersState(state, 'active');

    expect(state.membersPagination.page).toBe(1);
    expect(state.signupPagination.page).toBe(3);
  });

  it.each([
    ['state', 'setSignupState', 'noob'],
    ['step', 'setSignupStepFilters', { payment: 'complete' }],
  ] as const)(
    'sends only the signup tab back on a %s filter change',
    (_, mutation, payload) => {
      const state = pagedState();
      mutations[mutation](state, payload);

      expect(state.signupPagination).toEqual({
        sortBy: 'registered',
        descending: false,
        page: 1,
        rowsPerPage: 15,
      });
      expect(state.membersPagination.page).toBe(4);
    }
  );

  it('keeps the page when only the pagination changes', () => {
    const state = pagedState();
    mutations.setMembersPagination(state, {
      ...state.membersPagination,
      page: 5,
    });

    expect(state.membersPagination.page).toBe(5);
  });
});
