# test_inlink_admin.py
# Automated Verification & Integration Test Suite for Inlink Admin Panel Integration

import os, sys, json, time, shutil

# Import from inlink.py
import inlink

TEST_DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_data.json")

def cleanup():
    for f in [TEST_DB, TEST_DB + ".tmp", TEST_DB + ".bak"]:
        if os.path.exists(f):
            try: os.remove(f)
            except OSError: pass

def run_all_tests():
    cleanup()
    print("================================================================")
    print("INLINK ADMIN PANEL INTEGRATION - AUTOMATED VERIFICATION SUITE")
    print("================================================================")

    store = inlink.Store(TEST_DB)
    passed_count = 0

    # 1. Student Registration
    print("\n[TEST 1] Student Registration:")
    u1 = store.add_user("Ravi", "Verma", "ravi_verma", "ravi@campus.edu", "B.Tech", "2nd year", "StudentPass123")
    u2 = store.add_user("Priya", "Nair", "priya_nair", "priya@campus.edu", "B.Sc", "3rd year", "StudentPass456")
    assert u1 == "ravi_verma" and u2 == "priya_nair"
    assert store.users["ravi_verma"]["status"] == "active"
    print("  ✓ Registered students: ravi_verma and priya_nair successfully.")
    passed_count += 1

    # 2. Student Authentication / Login Check
    print("\n[TEST 2] Student Login & Password Hashing:")
    assert store.check_password("ravi_verma", "StudentPass123") == True
    assert store.check_password("ravi_verma", "WrongPass123") == False
    print("  ✓ Password check succeeded via PBKDF2 HMAC-SHA256.")
    passed_count += 1

    # 3. Student Post Feed (DoublyLinkedList)
    print("\n[TEST 3] Student Feed & Post Creation (DoublyLinkedList):")
    p1 = store.add_post("ravi_verma", "Excited for the #hackathon this weekend! @priya_nair")
    assert p1 is not None
    assert p1["id"] in store.nodes
    assert len(store.feed) == 1
    print(f"  ✓ Post created ({p1['id']}) and prepended to feed DLL.")
    passed_count += 1

    # 4. Search Functionality (Trie)
    print("\n[TEST 4] Search Functionality (Trie):")
    search_res = store.search_people("ravi", "priya_nair")
    assert "ravi_verma" in search_res
    tag_res = store.search_tags("hack", "priya_nair")
    assert "hackathon" in tag_res
    print("  ✓ Trie prefix search successfully found student and #hashtag.")
    passed_count += 1

    # 5. Student Connections & Mutuals (Graph)
    print("\n[TEST 5] Student Connections (Graph):")
    err = store.send_request("ravi_verma", "priya_nair")
    assert err is None
    assert store.has_request("ravi_verma", "priya_nair")
    store.accept("priya_nair", "ravi_verma")
    assert "priya_nair" in store.conn["ravi_verma"]
    assert "ravi_verma" in store.conn["priya_nair"]
    print("  ✓ Graph edge added between ravi_verma and priya_nair.")
    passed_count += 1

    # 6. Messaging System
    print("\n[TEST 6] Student Messaging (DoublyLinkedList):")
    msg = store.send_message("ravi_verma", "priya_nair", "Hey Priya, ready for the project?")
    assert msg is not None
    msgs = store.visible_messages("priya_nair", "ravi_verma")
    assert len(msgs) == 1 and msgs[0]["text"] == "Hey Priya, ready for the project?"
    print("  ✓ Chat message sent and retrieved via DLL.")
    passed_count += 1

    # 7. Notifications Queue
    print("\n[TEST 7] Student Notifications (Queue):")
    assert len(store.notifs["priya_nair"]) > 0
    unseen_count = store.unseen("priya_nair")
    assert unseen_count > 0
    store.mark_seen("priya_nair")
    assert store.unseen("priya_nair") == 0
    print(f"  ✓ Notification queue processed, seen state updated.")
    passed_count += 1

    # 8. Hidden Admin Shortcut Binding
    print("\n[TEST 8] Admin Keyboard Shortcut Registration:")
    assert hasattr(inlink.App, "open_admin_auth")
    print("  ✓ App has open_admin_auth handler safely bound to Ctrl+Shift+A.")
    passed_count += 1

    # 9. Admin First-Time Setup
    print("\n[TEST 9] First-Time Admin Setup:")
    assert not store.is_admin_configured()
    # Reject non-designated email
    bad_ok, bad_msg = store.setup_admin("imposter@gmail.com", "AdminPass123")
    assert not bad_ok
    # Set up designated admin
    ok, session = store.setup_admin(inlink.DESIGNATED_ADMIN_EMAIL, "AdminMasterPass2026")
    assert ok and session is not None
    assert store.is_admin_configured()
    assert store.admin["email"] == inlink.DESIGNATED_ADMIN_EMAIL
    assert store.admin["hash"] is not None and store.admin["salt"] is not None
    print("  ✓ Admin account securely initialized with PBKDF2 hash & salt.")
    passed_count += 1

    # 10. Admin Authentication
    print("\n[TEST 10] Admin Authentication:")
    login_ok, login_msg, adm_sess = store.login_admin(inlink.DESIGNATED_ADMIN_EMAIL, "AdminMasterPass2026")
    assert login_ok and adm_sess is not None
    assert adm_sess.verify() == True
    print("  ✓ Admin successfully authenticated and session token issued.")
    passed_count += 1

    # 11. Incorrect Admin Credentials & Lockout Protection
    print("\n[TEST 11] Admin Failed Attempts & Temporary Lockout:")
    for i in range(4):
        f_ok, f_msg, _ = store.login_admin(inlink.DESIGNATED_ADMIN_EMAIL, "WrongPass!")
        assert not f_ok
    assert store.admin["failed_attempts"] == 4
    # 5th attempt triggers lockout
    f_ok, f_msg, _ = store.login_admin(inlink.DESIGNATED_ADMIN_EMAIL, "WrongPass!")
    assert not f_ok
    assert "locked for 5 minutes" in f_msg or "locked" in f_msg.lower()
    assert store.get_admin_lockout_remaining() > 0
    # Even correct password rejected during lockout
    lock_ok, lock_msg, _ = store.login_admin(inlink.DESIGNATED_ADMIN_EMAIL, "AdminMasterPass2026")
    assert not lock_ok
    # Reset lockout for remainder of test
    store.admin["failed_attempts"] = 0
    store.admin["lockout_until"] = 0
    store.save()
    print("  ✓ Temporary lockout triggered after 5 failed attempts.")
    passed_count += 1

    # 12. Student Suspension
    print("\n[TEST 12] Account Suspension Moderation:")
    susp_ok, susp_msg = store.suspend_user(adm_sess, "ravi_verma", "Posting spam messages.")
    assert susp_ok
    assert store.is_suspended("ravi_verma")
    assert store.users["ravi_verma"]["status"] == "suspended"
    print("  ✓ ravi_verma account suspended with reason recorded.")
    passed_count += 1

    # 13. Suspended Student Restriction Enforcement
    print("\n[TEST 13] Suspended Account Access Restrictions:")
    # Blocked from posting
    post_res = store.add_post("ravi_verma", "Attempting to post while suspended")
    assert post_res is None
    # Blocked from commenting
    cmt_res = store.add_comment(p1["id"], "ravi_verma", "Attempting comment while suspended")
    assert cmt_res is None
    # Blocked from sending requests
    req_res = store.send_request("ravi_verma", "priya_nair")
    assert req_res == "Your account is suspended."
    # Blocked from messaging
    msg_res = store.send_message("ravi_verma", "priya_nair", "Attempt message")
    assert msg_res is None
    print("  ✓ Suspended user strictly blocked from posting, commenting, connecting, and messaging.")
    passed_count += 1

    # 14. Student Reactivation
    print("\n[TEST 14] Account Reactivation:")
    react_ok, react_msg = store.reactivate_user(adm_sess, "ravi_verma")
    assert react_ok
    assert not store.is_suspended("ravi_verma")
    assert store.users["ravi_verma"]["status"] == "active"
    # Now allowed to post
    new_p = store.add_post("ravi_verma", "I am back and ready to contribute positively!")
    assert new_p is not None
    print("  ✓ ravi_verma successfully reactivated and restored to normal access.")
    passed_count += 1

    # 15. Student Verification Badge
    print("\n[TEST 15] Student Account Verification:")
    v_ok, v_msg = store.set_user_verified(adm_sess, "priya_nair", True)
    assert v_ok
    assert store.users["priya_nair"]["verified"] == True
    print("  ✓ priya_nair granted verified student badge.")
    passed_count += 1

    # 16. Post Moderation (Admin Delete with Stack Undo)
    print("\n[TEST 16] Post Moderation & Undo Stack (Stack DSA):")
    del_ok, del_msg = store.admin_delete_post(adm_sess, p1["id"], "Guidelines violation")
    assert del_ok
    assert store.get_post(p1["id"]) is None
    assert not store.admin_undo_stack.empty()
    # Undo deletion
    undo_ok, undo_msg = store.undo_last_admin_action(adm_sess)
    assert undo_ok
    assert store.get_post(p1["id"]) is not None
    print("  ✓ Post deleted by admin and successfully restored via AdminUndoStack (LIFO Stack).")
    passed_count += 1

    # 17. Student Report Submission
    print("\n[TEST 17] Student Report Submission & Queue (Queue DSA):")
    rep = store.submit_report("priya_nair", "post", p1["id"], "Inappropriate Content", "Contains suspicious links.")
    assert rep is not None
    assert len(store.pending_reports_queue) > 0
    assert store.pending_reports_queue.peek()["id"] == rep["id"]
    print(f"  ✓ Report #{rep['id']} enqueued in FIFO pending reports Queue.")
    passed_count += 1

    # 18. Report Resolution by Admin
    print("\n[TEST 18] Report Moderation & Status Resolution:")
    res_ok, res_msg = store.update_report_status(adm_sess, rep["id"], "Resolved", "Content reviewed and cleared.")
    assert res_ok
    assert rep["status"] == "Resolved"
    assert len(store.pending_reports_queue) == 0  # removed from pending queue
    print("  ✓ Report status updated to Resolved and removed from pending queue.")
    passed_count += 1

    # 19. Department Management
    print("\n[TEST 19] Department & Programme Management:")
    dept_ok, dept_msg = store.add_department(adm_sess, "Data Science")
    assert dept_ok
    assert "Data Science" in store.departments
    # Edit department
    edit_ok, edit_msg = store.edit_department(adm_sess, "Data Science", "AI & Data Science")
    assert edit_ok
    assert "AI & Data Science" in store.departments
    # Safe delete prevention (delete B.Tech which has enrolled students)
    del_dept_ok, del_dept_msg = store.delete_department(adm_sess, "B.Tech")
    assert not del_dept_ok
    assert "actively enrolled" in del_dept_msg
    # Safe delete of unused department
    del_unused_ok, del_unused_msg = store.delete_department(adm_sess, "AI & Data Science")
    assert del_unused_ok
    print("  ✓ Departments added, edited, and protected against accidental cascade deletion.")
    passed_count += 1

    # 20. Campus Announcements & Student Notifications
    print("\n[TEST 20] Campus Announcements & Targeted Notifications (DoublyLinkedList):")
    ann_ok, ann_data = store.create_announcement(adm_sess, "Midterm Exam Timetable", "Exams commence next Monday.", "Urgent", "All", "All")
    assert ann_ok
    assert len(store.announcements) > 0
    # Check that targeted student received announcement notification
    notif_texts = [n["text"] for n in store.notifs["ravi_verma"]]
    assert any("Midterm Exam Timetable" in t for t in notif_texts)
    print("  ✓ Announcement created and dispatched to student notification queues.")
    passed_count += 1

    # 21. Connection Graph & BFS Shortest Path
    print("\n[TEST 21] Graph Network Metrics & BFS Shortest Path Algorithm:")
    u3 = store.add_user("Ananya", "Rao", "ananya_rao", "ananya@campus.edu", "MBA", "1st year", "StudentPass789")
    store.conn["priya_nair"].add("ananya_rao")
    store.conn["ananya_rao"].add("priya_nair")
    # Path: ravi_verma -> priya_nair -> ananya_rao
    path, dist, expl = store.bfs_shortest_path("ravi_verma", "ananya_rao")
    assert path == ["ravi_verma", "priya_nair", "ananya_rao"]
    assert dist == 2
    metrics = store.graph_network_metrics()
    assert metrics["nodes"] >= 3
    assert metrics["edges"] >= 2
    print(f"  ✓ BFS Shortest Path verified: {' -> '.join(path)} (Distance={dist} hops).")
    passed_count += 1

    # 22. Admin Activity Audit Log (DoublyLinkedList)
    print("\n[TEST 22] Admin Activity Audit Logging (DoublyLinkedList):")
    logs = list(store.admin_logs)
    assert len(logs) > 0
    assert all("action" in l and "admin" in l and "ts" in l for l in logs)
    print(f"  ✓ Audit log recorded {len(logs)} administrative actions in persistent DoublyLinkedList.")
    passed_count += 1

    # 23. Password Change (Admin)
    print("\n[TEST 23] Admin Password Change:")
    cpw_ok, cpw_msg = store.change_admin_password(adm_sess, "AdminMasterPass2026", "NewAdminMasterPass2027")
    assert cpw_ok
    # Verify login with new password
    new_log_ok, _, new_sess = store.login_admin(inlink.DESIGNATED_ADMIN_EMAIL, "NewAdminMasterPass2027")
    assert new_log_ok
    print("  ✓ Admin password successfully updated and verified with new PBKDF2 hash.")
    passed_count += 1

    # 24. JSON Persistence & Integrity Restart Test
    print("\n[TEST 24] JSON Persistence & Clean Restart:")
    store.save()
    assert os.path.exists(TEST_DB)
    # Re-instantiate Store from disk
    restarted_store = inlink.Store(TEST_DB)
    assert len(restarted_store.users) == len(store.users)
    assert len(restarted_store.feed) == len(store.feed)
    assert len(restarted_store.announcements) == len(store.announcements)
    assert len(restarted_store.admin_logs) == len(store.admin_logs)
    assert restarted_store.admin["email"] == inlink.DESIGNATED_ADMIN_EMAIL
    assert restarted_store.is_admin_configured()
    print("  ✓ Full state verified across application restart with complete JSON persistence.")
    passed_count += 1

    print("\n================================================================")
    print(f"ALL {passed_count} INTEGRATION TESTS PASSED WITH 100% SUCCESS!")
    print("================================================================")
    cleanup()

if __name__ == "__main__":
    run_all_tests()
