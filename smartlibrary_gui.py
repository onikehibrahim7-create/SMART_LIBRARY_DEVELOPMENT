import sys
from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *
import psycopg2
from psycopg2 import sql
from datetime import datetime, timedelta

# Database connection parameters - adjust as needed
DB_PARAMS = {
    'dbname': 'smartlibrary_005',
    'user': 'postgres',  # Change to your PostgreSQL user
    'password': '1977',  # Change to your PostgreSQL password
    'host': 'localhost',
    'port': '5432'
}


class LibraryApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SmartLibrary System")
        self.resize(1200, 900)  # Larger initial window size

        self.conn = None
        self.current_user = None
        self.current_role = None

        self.connect_db()
        if self.conn:
            self.update_overdue_loans()
            self.show_login_screen()
        else:
            QMessageBox.critical(self, "Error", "Failed to connect to database")
            self.close()

    def connect_db(self):
        try:
            self.conn = psycopg2.connect(**DB_PARAMS)
        except Exception as e:
            print(f"Database connection error: {e}")
            self.conn = None

    def update_overdue_loans(self):
        if not self.conn:
            return
        try:
            cur = self.conn.cursor()
            cur.execute("SELECT update_overdue_loans();")
            self.conn.commit()
            cur.close()
        except Exception as e:
            print(f"Error updating overdue loans: {e}")

    def show_login_screen(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        label = QLabel("SmartLibrary Login")
        layout.addWidget(label)

        form_layout = QFormLayout()
        self.username_entry = QLineEdit()
        form_layout.addRow("Username:", self.username_entry)
        self.password_entry = QLineEdit()
        self.password_entry.setEchoMode(QLineEdit.Password)
        form_layout.addRow("Password:", self.password_entry)
        layout.addLayout(form_layout)

        button = QPushButton("Login")
        button.clicked.connect(self.login)
        layout.addWidget(button)

        self.setCentralWidget(page)

    def login(self):
        username = self.username_entry.text()
        password = self.password_entry.text()

        if not username or not password:
            QMessageBox.critical(self, "Error", "Please enter username and password")
            return

        try:
            cur = self.conn.cursor()
            query = sql.SQL("""
                SELECT u.id, r.name, u.name
                FROM users u
                JOIN roles r ON u.role_id = r.id
                WHERE u.username = %s 
                AND u.password_hash = crypt(%s, u.password_hash)
            """)
            cur.execute(query, (username, password))
            user = cur.fetchone()
            cur.close()

            if user:
                self.current_user = {'id': user[0], 'role': user[1], 'name': user[2]}
                self.current_role = user[1]
                if self.current_role == 'Member':
                    self.show_member_dashboard()
                else:
                    self.show_librarian_dashboard()
            else:
                QMessageBox.critical(self, "Error", "Invalid username or password")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Login failed: {e}")

    # ==================== MEMBER INTERFACE ====================

    def show_member_dashboard(self):
        self.update_overdue_loans()

        page = QWidget()
        layout = QVBoxLayout(page)

        label = QLabel(f"Welcome, {self.current_user['name']} (Member)")
        layout.addWidget(label)

        button_search = QPushButton("Search Books")
        button_search.clicked.connect(self.show_search_books)
        layout.addWidget(button_search)

        button_loans = QPushButton("My Loans")
        button_loans.clicked.connect(self.show_my_loans)
        layout.addWidget(button_loans)

        button_clubs = QPushButton("Book Clubs")
        button_clubs.clicked.connect(self.show_book_clubs)
        layout.addWidget(button_clubs)

        button_logout = QPushButton("Logout")
        button_logout.clicked.connect(self.show_login_screen)
        layout.addWidget(button_logout)

        # Show current loans summary
        loans_label = QLabel("Current Loans:")
        layout.addWidget(loans_label)

        loans = self.get_member_loans(self.get_member_id())
        tree = QTableWidget(len(loans), 4)
        tree.setHorizontalHeaderLabels(['Book', 'Borrow Date', 'Due Date', 'Status'])
        tree.setSelectionBehavior(QAbstractItemView.SelectRows)
        tree.verticalHeader().setDefaultSectionSize(100)  # Even larger row height
        tree.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)  # Stretch columns
        for i, loan in enumerate(loans):
            tree.setItem(i, 0, QTableWidgetItem(loan['title']))
            tree.setItem(i, 1, QTableWidgetItem(str(loan['borrow_date'])))
            tree.setItem(i, 2, QTableWidgetItem(str(loan['due_date'])))
            tree.setItem(i, 3, QTableWidgetItem(loan['status']))
        layout.addWidget(tree)

        self.setCentralWidget(page)

    def get_member_id(self):
        try:
            cur = self.conn.cursor()
            cur.execute("SELECT id FROM members WHERE user_id = %s", (self.current_user['id'],))
            member_id = cur.fetchone()[0]
            cur.close()
            return member_id
        except:
            return None

    def get_member_loans(self, member_id):
        try:
            cur = self.conn.cursor()
            cur.execute("""
                SELECT b.title, l.borrow_date, l.due_date, l.status
                FROM loans l
                JOIN books b ON l.book_id = b.id
                WHERE l.member_id = %s AND l.status IN ('Active', 'Overdue')
            """, (member_id,))
            loans = [{'title': row[0], 'borrow_date': row[1], 'due_date': row[2], 'status': row[3]} for row in
                     cur.fetchall()]
            cur.close()
            return loans
        except:
            return []

    def show_search_books(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        label = QLabel("Search Books")
        layout.addWidget(label)

        search_layout = QHBoxLayout()
        search_label = QLabel("Search by Title/Genre/Author:")
        search_layout.addWidget(search_label)
        self.search_entry = QLineEdit()
        search_layout.addWidget(self.search_entry)
        button_search = QPushButton("Search")
        button_search.clicked.connect(self.perform_book_search)
        search_layout.addWidget(button_search)
        layout.addLayout(search_layout)

        self.book_table = QTableWidget(0, 5)
        self.book_table.setHorizontalHeaderLabels(['ID', 'Title', 'Author', 'Genre', 'Available'])
        self.book_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.book_table.verticalHeader().setDefaultSectionSize(100)  # Even larger row height
        self.book_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)  # Stretch columns
        layout.addWidget(self.book_table)

        button_borrow = QPushButton("Borrow Selected")
        button_borrow.clicked.connect(self.borrow_selected_book)
        layout.addWidget(button_borrow)

        button_back = QPushButton("Back")
        button_back.clicked.connect(self.show_member_dashboard)
        layout.addWidget(button_back)

        self.setCentralWidget(page)

    def perform_book_search(self):
        search_term = f"%{self.search_entry.text()}%"
        try:
            cur = self.conn.cursor()
            cur.execute("""
                SELECT b.id, b.title, a.name, b.genre, b.available
                FROM books b
                JOIN authors a ON b.author_id = a.id
                WHERE b.title ILIKE %s OR b.genre ILIKE %s OR a.name ILIKE %s
            """, (search_term, search_term, search_term))
            books = cur.fetchall()
            cur.close()

            self.book_table.setRowCount(len(books))
            for i, book in enumerate(books):
                available = 'Yes' if book[4] else 'No'
                self.book_table.setItem(i, 0, QTableWidgetItem(str(book[0])))
                self.book_table.setItem(i, 1, QTableWidgetItem(book[1]))
                self.book_table.setItem(i, 2, QTableWidgetItem(book[2]))
                self.book_table.setItem(i, 3, QTableWidgetItem(book[3]))
                self.book_table.setItem(i, 4, QTableWidgetItem(available))
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Search failed: {e}")

    def borrow_selected_book(self):
        row = self.book_table.currentRow()
        if row == -1:
            QMessageBox.critical(self, "Error", "Select a book to borrow")
            return

        book_id = self.book_table.item(row, 0).text()
        member_id = self.get_member_id()

        try:
            cur = self.conn.cursor()
            cur.execute("""
                INSERT INTO loans (book_id, member_id)
                VALUES (%s, %s)
            """, (book_id, member_id))
            cur.execute("UPDATE books SET available = FALSE WHERE id = %s", (book_id,))
            self.conn.commit()
            cur.close()
            QMessageBox.information(self, "Success", "Book borrowed successfully")
            self.perform_book_search()
        except Exception as e:
            self.conn.rollback()
            QMessageBox.critical(self, "Error", f"Borrow failed: {str(e)}")

    def show_my_loans(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        label = QLabel("My Loans")
        layout.addWidget(label)

        loans = self.get_all_member_loans(self.get_member_id())
        tree = QTableWidget(len(loans), 5)
        tree.setHorizontalHeaderLabels(['Book', 'Borrow Date', 'Due Date', 'Return Date', 'Status'])
        tree.setSelectionBehavior(QAbstractItemView.SelectRows)
        tree.verticalHeader().setDefaultSectionSize(100)  # Even larger row height
        tree.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)  # Stretch columns
        for i, loan in enumerate(loans):
            tree.setItem(i, 0, QTableWidgetItem(loan['title']))
            tree.setItem(i, 1, QTableWidgetItem(str(loan['borrow_date'])))
            tree.setItem(i, 2, QTableWidgetItem(str(loan['due_date'])))
            tree.setItem(i, 3, QTableWidgetItem(str(loan['return_date']) if loan['return_date'] else ''))
            tree.setItem(i, 4, QTableWidgetItem(loan['status']))
        layout.addWidget(tree)

        button_back = QPushButton("Back")
        button_back.clicked.connect(self.show_member_dashboard)
        layout.addWidget(button_back)

        self.setCentralWidget(page)

    def get_all_member_loans(self, member_id):
        try:
            cur = self.conn.cursor()
            cur.execute("""
                SELECT b.title, l.borrow_date, l.due_date, l.return_date, l.status
                FROM loans l
                JOIN books b ON l.book_id = b.id
                WHERE l.member_id = %s
                ORDER BY l.borrow_date DESC
            """, (member_id,))
            loans = [
                {'title': row[0], 'borrow_date': row[1], 'due_date': row[2], 'return_date': row[3], 'status': row[4]}
                for row in cur.fetchall()]
            cur.close()
            return loans
        except:
            return []

    def show_book_clubs(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        label = QLabel("Book Clubs")
        layout.addWidget(label)

        clubs = self.get_all_book_clubs()
        self.club_table = QTableWidget(len(clubs), 4)
        self.club_table.setHorizontalHeaderLabels(['ID', 'Name', 'Description', 'Joined'])
        self.club_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.club_table.verticalHeader().setDefaultSectionSize(100)  # Even larger row height
        self.club_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)  # Stretch columns
        for i, club in enumerate(clubs):
            joined = 'Yes' if self.is_member_in_club(club['id']) else 'No'
            self.club_table.setItem(i, 0, QTableWidgetItem(str(club['id'])))
            self.club_table.setItem(i, 1, QTableWidgetItem(club['name']))
            self.club_table.setItem(i, 2, QTableWidgetItem(club['description']))
            self.club_table.setItem(i, 3, QTableWidgetItem(joined))
        layout.addWidget(self.club_table)

        button_join = QPushButton("Join Selected")
        button_join.clicked.connect(self.join_selected_club)
        layout.addWidget(button_join)

        button_leave = QPushButton("Leave Selected")
        button_leave.clicked.connect(self.leave_selected_club)
        layout.addWidget(button_leave)

        button_back = QPushButton("Back")
        button_back.clicked.connect(self.show_member_dashboard)
        layout.addWidget(button_back)

        self.setCentralWidget(page)

    def get_all_book_clubs(self):
        try:
            cur = self.conn.cursor()
            cur.execute("SELECT id, name, description FROM book_clubs")
            clubs = [{'id': row[0], 'name': row[1], 'description': row[2]} for row in cur.fetchall()]
            cur.close()
            return clubs
        except:
            return []

    def is_member_in_club(self, club_id):
        member_id = self.get_member_id()
        try:
            cur = self.conn.cursor()
            cur.execute("SELECT 1 FROM book_club_members WHERE club_id = %s AND member_id = %s", (club_id, member_id))
            exists = cur.fetchone() is not None
            cur.close()
            return exists
        except:
            return False

    def join_selected_club(self):
        row = self.club_table.currentRow()
        if row == -1:
            QMessageBox.critical(self, "Error", "Select a club to join")
            return

        club_id = self.club_table.item(row, 0).text()
        if self.is_member_in_club(club_id):
            QMessageBox.information(self, "Info", "Already joined")
            return

        member_id = self.get_member_id()
        try:
            cur = self.conn.cursor()
            cur.execute("INSERT INTO book_club_members (club_id, member_id) VALUES (%s, %s)", (club_id, member_id))
            self.conn.commit()
            cur.close()
            QMessageBox.information(self, "Success", "Joined club successfully")
            self.show_book_clubs()
        except Exception as e:
            self.conn.rollback()
            QMessageBox.critical(self, "Error", f"Join failed: {e}")

    def leave_selected_club(self):
        row = self.club_table.currentRow()
        if row == -1:
            QMessageBox.critical(self, "Error", "Select a club to leave")
            return

        club_id = self.club_table.item(row, 0).text()
        if not self.is_member_in_club(club_id):
            QMessageBox.information(self, "Info", "Not a member")
            return

        member_id = self.get_member_id()
        try:
            cur = self.conn.cursor()
            cur.execute("DELETE FROM book_club_members WHERE club_id = %s AND member_id = %s", (club_id, member_id))
            self.conn.commit()
            cur.close()
            QMessageBox.information(self, "Success", "Left club successfully")
            self.show_book_clubs()
        except Exception as e:
            self.conn.rollback()
            QMessageBox.critical(self, "Error", f"Leave failed: {e}")

    # ==================== LIBRARIAN INTERFACE ====================

    def show_librarian_dashboard(self):
        self.update_overdue_loans()

        page = QWidget()
        layout = QVBoxLayout(page)

        label = QLabel(f"Welcome, {self.current_user['name']} (Librarian)")
        layout.addWidget(label)

        button_books = QPushButton("Manage Books")
        button_books.clicked.connect(self.show_manage_books)
        layout.addWidget(button_books)

        button_authors = QPushButton("Manage Authors")
        button_authors.clicked.connect(self.show_manage_authors)
        layout.addWidget(button_authors)

        button_members = QPushButton("Manage Members")
        button_members.clicked.connect(self.show_manage_members)
        layout.addWidget(button_members)

        button_loans = QPushButton("Manage Loans")
        button_loans.clicked.connect(self.show_manage_loans)
        layout.addWidget(button_loans)

        button_clubs = QPushButton("Manage Book Clubs")
        button_clubs.clicked.connect(self.show_manage_book_clubs)
        layout.addWidget(button_clubs)

        button_logout = QPushButton("Logout")
        button_logout.clicked.connect(self.show_login_screen)
        layout.addWidget(button_logout)

        self.setCentralWidget(page)

    def show_manage_books(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        label = QLabel("Manage Books")
        layout.addWidget(label)

        self.book_table_admin = QTableWidget(0, 6)
        self.book_table_admin.setHorizontalHeaderLabels(['ID', 'Title', 'ISBN', 'Genre', 'Available', 'Author'])
        self.book_table_admin.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.book_table_admin.verticalHeader().setDefaultSectionSize(100)  # Even larger row height
        self.book_table_admin.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)  # Stretch columns
        self.load_all_books()
        layout.addWidget(self.book_table_admin)

        btn_layout = QHBoxLayout()
        button_add = QPushButton("Add Book")
        button_add.clicked.connect(self.add_book_window)
        btn_layout.addWidget(button_add)

        button_edit = QPushButton("Edit Selected")
        button_edit.clicked.connect(self.edit_book_window)
        btn_layout.addWidget(button_edit)

        button_delete = QPushButton("Delete Selected")
        button_delete.clicked.connect(self.delete_selected_book)
        btn_layout.addWidget(button_delete)

        button_back = QPushButton("Back")
        button_back.clicked.connect(self.show_librarian_dashboard)
        btn_layout.addWidget(button_back)
        layout.addLayout(btn_layout)

        self.setCentralWidget(page)

    def load_all_books(self):
        try:
            cur = self.conn.cursor()
            cur.execute("""
                SELECT b.id, b.title, b.isbn, b.genre, b.available, a.name
                FROM books b
                LEFT JOIN authors a ON b.author_id = a.id
            """)
            books = cur.fetchall()
            cur.close()

            self.book_table_admin.setRowCount(len(books))
            for i, book in enumerate(books):
                available = 'Yes' if book[4] else 'No'
                self.book_table_admin.setItem(i, 0, QTableWidgetItem(str(book[0])))
                self.book_table_admin.setItem(i, 1, QTableWidgetItem(book[1]))
                self.book_table_admin.setItem(i, 2, QTableWidgetItem(book[2]))
                self.book_table_admin.setItem(i, 3, QTableWidgetItem(book[3]))
                self.book_table_admin.setItem(i, 4, QTableWidgetItem(available))
                self.book_table_admin.setItem(i, 5, QTableWidgetItem(book[5] if book[5] else ''))
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Load books failed: {e}")

    def add_book_window(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Add Book")
        dialog.resize(600, 400)  # Larger dialog
        layout = QFormLayout(dialog)

        title_entry = QLineEdit()
        layout.addRow("Title:", title_entry)

        isbn_entry = QLineEdit()
        layout.addRow("ISBN:", isbn_entry)

        genre_entry = QLineEdit()
        layout.addRow("Genre:", genre_entry)

        author_id_entry = QLineEdit()
        layout.addRow("Author ID:", author_id_entry)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addRow(buttons)

        if dialog.exec_() == QDialog.Accepted:
            title = title_entry.text()
            isbn = isbn_entry.text()
            genre = genre_entry.text()
            author_id = author_id_entry.text()

            if not all([title, isbn, genre, author_id]):
                QMessageBox.critical(self, "Error", "All fields required")
                return

            try:
                cur = self.conn.cursor()
                cur.execute("""
                    INSERT INTO books (title, isbn, genre, author_id)
                    VALUES (%s, %s, %s, %s)
                """, (title, isbn, genre, author_id))
                self.conn.commit()
                cur.close()
                QMessageBox.information(self, "Success", "Book added")
                self.load_all_books()
            except Exception as e:
                self.conn.rollback()
                QMessageBox.critical(self, "Error", f"Add failed: {e}")

    def edit_book_window(self):
        row = self.book_table_admin.currentRow()
        if row == -1:
            QMessageBox.critical(self, "Error", "Select a book to edit")
            return

        book_id = self.book_table_admin.item(row, 0).text()

        dialog = QDialog(self)
        dialog.setWindowTitle("Edit Book")
        dialog.resize(600, 400)  # Larger dialog
        layout = QFormLayout(dialog)

        title_entry = QLineEdit(self.book_table_admin.item(row, 1).text())
        layout.addRow("Title:", title_entry)

        isbn_entry = QLineEdit(self.book_table_admin.item(row, 2).text())
        layout.addRow("ISBN:", isbn_entry)

        genre_entry = QLineEdit(self.book_table_admin.item(row, 3).text())
        layout.addRow("Genre:", genre_entry)

        author_id_entry = QLineEdit()
        try:
            cur = self.conn.cursor()
            cur.execute("SELECT author_id FROM books WHERE id = %s", (book_id,))
            author_id = cur.fetchone()[0]
            author_id_entry.setText(str(author_id) if author_id else '')
            cur.close()
        except:
            pass
        layout.addRow("Author ID:", author_id_entry)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addRow(buttons)

        if dialog.exec_() == QDialog.Accepted:
            title = title_entry.text()
            isbn = isbn_entry.text()
            genre = genre_entry.text()
            author_id = author_id_entry.text()

            if not all([title, isbn, genre, author_id]):
                QMessageBox.critical(self, "Error", "All fields required")
                return

            try:
                cur = self.conn.cursor()
                cur.execute("""
                    UPDATE books 
                    SET title = %s, isbn = %s, genre = %s, author_id = %s
                    WHERE id = %s
                """, (title, isbn, genre, author_id, book_id))
                self.conn.commit()
                cur.close()
                QMessageBox.information(self, "Success", "Book updated")
                self.load_all_books()
            except Exception as e:
                self.conn.rollback()
                QMessageBox.critical(self, "Error", f"Update failed: {e}")

    def delete_selected_book(self):
        row = self.book_table_admin.currentRow()
        if row == -1:
            QMessageBox.critical(self, "Error", "Select a book to delete")
            return

        book_id = self.book_table_admin.item(row, 0).text()
        reply = QMessageBox.question(self, "Confirm", "Delete this book?", QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            try:
                cur = self.conn.cursor()
                cur.execute("DELETE FROM books WHERE id = %s", (book_id,))
                self.conn.commit()
                cur.close()
                QMessageBox.information(self, "Success", "Book deleted")
                self.load_all_books()
            except Exception as e:
                self.conn.rollback()
                QMessageBox.critical(self, "Error", f"Delete failed: {e}")

    def show_manage_authors(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        label = QLabel("Manage Authors")
        layout.addWidget(label)

        self.author_table = QTableWidget(0, 3)
        self.author_table.setHorizontalHeaderLabels(['ID', 'Name', 'Bio'])
        self.author_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.author_table.verticalHeader().setDefaultSectionSize(100)  # Even larger row height
        self.author_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)  # Stretch columns
        self.load_all_authors()
        layout.addWidget(self.author_table)

        btn_layout = QHBoxLayout()
        button_add = QPushButton("Add Author")
        button_add.clicked.connect(self.add_author_window)
        btn_layout.addWidget(button_add)

        button_edit = QPushButton("Edit Selected")
        button_edit.clicked.connect(self.edit_author_window)
        btn_layout.addWidget(button_edit)

        button_delete = QPushButton("Delete Selected")
        button_delete.clicked.connect(self.delete_selected_author)
        btn_layout.addWidget(button_delete)

        button_back = QPushButton("Back")
        button_back.clicked.connect(self.show_librarian_dashboard)
        btn_layout.addWidget(button_back)
        layout.addLayout(btn_layout)

        self.setCentralWidget(page)

    def load_all_authors(self):
        try:
            cur = self.conn.cursor()
            cur.execute("SELECT id, name, bio FROM authors")
            authors = cur.fetchall()
            cur.close()

            self.author_table.setRowCount(len(authors))
            for i, author in enumerate(authors):
                self.author_table.setItem(i, 0, QTableWidgetItem(str(author[0])))
                self.author_table.setItem(i, 1, QTableWidgetItem(author[1]))
                self.author_table.setItem(i, 2, QTableWidgetItem(author[2] if author[2] else ''))
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Load authors failed: {e}")

    def add_author_window(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Add Author")
        dialog.resize(600, 400)  # Larger dialog
        layout = QFormLayout(dialog)

        name_entry = QLineEdit()
        layout.addRow("Name:", name_entry)

        bio_entry = QLineEdit()
        layout.addRow("Bio:", bio_entry)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addRow(buttons)

        if dialog.exec_() == QDialog.Accepted:
            name = name_entry.text()
            bio = bio_entry.text()

            if not name:
                QMessageBox.critical(self, "Error", "Name required")
                return

            try:
                cur = self.conn.cursor()
                cur.execute("INSERT INTO authors (name, bio) VALUES (%s, %s)", (name, bio))
                self.conn.commit()
                cur.close()
                QMessageBox.information(self, "Success", "Author added")
                self.load_all_authors()
            except Exception as e:
                self.conn.rollback()
                QMessageBox.critical(self, "Error", f"Add failed: {e}")

    def edit_author_window(self):
        row = self.author_table.currentRow()
        if row == -1:
            QMessageBox.critical(self, "Error", "Select an author to edit")
            return

        author_id = self.author_table.item(row, 0).text()

        dialog = QDialog(self)
        dialog.setWindowTitle("Edit Author")
        dialog.resize(600, 400)  # Larger dialog
        layout = QFormLayout(dialog)

        name_entry = QLineEdit(self.author_table.item(row, 1).text())
        layout.addRow("Name:", name_entry)

        bio_entry = QLineEdit(self.author_table.item(row, 2).text())
        layout.addRow("Bio:", bio_entry)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addRow(buttons)

        if dialog.exec_() == QDialog.Accepted:
            name = name_entry.text()
            bio = bio_entry.text()

            if not name:
                QMessageBox.critical(self, "Error", "Name required")
                return

            try:
                cur = self.conn.cursor()
                cur.execute("UPDATE authors SET name = %s, bio = %s WHERE id = %s", (name, bio, author_id))
                self.conn.commit()
                cur.close()
                QMessageBox.information(self, "Success", "Author updated")
                self.load_all_authors()
            except Exception as e:
                self.conn.rollback()
                QMessageBox.critical(self, "Error", f"Update failed: {e}")

    def delete_selected_author(self):
        row = self.author_table.currentRow()
        if row == -1:
            QMessageBox.critical(self, "Error", "Select an author to delete")
            return

        author_id = self.author_table.item(row, 0).text()
        reply = QMessageBox.question(self, "Confirm", "Delete this author? (Books will have author set to NULL)",
                                     QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            try:
                cur = self.conn.cursor()
                cur.execute("DELETE FROM authors WHERE id = %s", (author_id,))
                self.conn.commit()
                cur.close()
                QMessageBox.information(self, "Success", "Author deleted")
                self.load_all_authors()
            except Exception as e:
                self.conn.rollback()
                QMessageBox.critical(self, "Error", f"Delete failed: {e}")

    def show_manage_members(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        label = QLabel("Manage Members")
        layout.addWidget(label)

        self.member_table = QTableWidget(0, 5)
        self.member_table.setHorizontalHeaderLabels(['ID', 'Name', 'Student ID', 'Email', 'Contact'])
        self.member_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.member_table.verticalHeader().setDefaultSectionSize(100)  # Even larger row height
        self.member_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)  # Stretch columns
        self.load_all_members()
        layout.addWidget(self.member_table)

        btn_layout = QHBoxLayout()
        button_add = QPushButton("Add Member")
        button_add.clicked.connect(self.add_member_window)
        btn_layout.addWidget(button_add)

        button_edit = QPushButton("Edit Selected")
        button_edit.clicked.connect(self.edit_member_window)
        btn_layout.addWidget(button_edit)

        button_delete = QPushButton("Delete Selected")
        button_delete.clicked.connect(self.delete_selected_member)
        btn_layout.addWidget(button_delete)

        button_back = QPushButton("Back")
        button_back.clicked.connect(self.show_librarian_dashboard)
        btn_layout.addWidget(button_back)
        layout.addLayout(btn_layout)

        self.setCentralWidget(page)

    def load_all_members(self):
        try:
            cur = self.conn.cursor()
            cur.execute("""
                SELECT m.id, u.name, m.student_id, u.email, m.contact
                FROM members m
                JOIN users u ON m.user_id = u.id
            """)
            members = cur.fetchall()
            cur.close()

            self.member_table.setRowCount(len(members))
            for i, member in enumerate(members):
                self.member_table.setItem(i, 0, QTableWidgetItem(str(member[0])))
                self.member_table.setItem(i, 1, QTableWidgetItem(member[1]))
                self.member_table.setItem(i, 2, QTableWidgetItem(member[2]))
                self.member_table.setItem(i, 3, QTableWidgetItem(member[3]))
                self.member_table.setItem(i, 4, QTableWidgetItem(member[4] if member[4] else ''))
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Load members failed: {e}")

    def add_member_window(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Add Member")
        dialog.resize(600, 500)  # Larger dialog
        layout = QFormLayout(dialog)

        username_entry = QLineEdit()
        layout.addRow("Username:", username_entry)

        password_entry = QLineEdit()
        password_entry.setEchoMode(QLineEdit.Password)
        layout.addRow("Password:", password_entry)

        name_entry = QLineEdit()
        layout.addRow("Name:", name_entry)

        email_entry = QLineEdit()
        layout.addRow("Email:", email_entry)

        student_id_entry = QLineEdit()
        layout.addRow("Student ID:", student_id_entry)

        contact_entry = QLineEdit()
        layout.addRow("Contact:", contact_entry)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addRow(buttons)

        if dialog.exec_() == QDialog.Accepted:
            username = username_entry.text()
            password = password_entry.text()
            name = name_entry.text()
            email = email_entry.text()
            student_id = student_id_entry.text()
            contact = contact_entry.text()

            if not all([username, password, name, email, student_id]):
                QMessageBox.critical(self, "Error", "Required fields missing")
                return

            try:
                cur = self.conn.cursor()
                cur.execute("SELECT id FROM roles WHERE name = 'Member'")
                role_id = cur.fetchone()[0]

                cur.execute("""
                    INSERT INTO users (username, password_hash, role_id, name, email)
                    VALUES (%s, crypt(%s, gen_salt('bf')), %s, %s, %s)
                    RETURNING id
                """, (username, password, role_id, name, email))
                user_id = cur.fetchone()[0]

                cur.execute("""
                    INSERT INTO members (user_id, student_id, contact)
                    VALUES (%s, %s, %s)
                """, (user_id, student_id, contact))
                self.conn.commit()
                cur.close()
                QMessageBox.information(self, "Success", "Member added")
                self.load_all_members()
            except Exception as e:
                self.conn.rollback()
                QMessageBox.critical(self, "Error", f"Add failed: {e}")

    def edit_member_window(self):
        row = self.member_table.currentRow()
        if row == -1:
            QMessageBox.critical(self, "Error", "Select a member to edit")
            return

        member_id = self.member_table.item(row, 0).text()

        dialog = QDialog(self)
        dialog.setWindowTitle("Edit Member")
        dialog.resize(600, 500)  # Larger dialog
        layout = QFormLayout(dialog)

        name_entry = QLineEdit(self.member_table.item(row, 1).text())
        layout.addRow("Name:", name_entry)

        email_entry = QLineEdit(self.member_table.item(row, 3).text())
        layout.addRow("Email:", email_entry)

        student_id_entry = QLineEdit(self.member_table.item(row, 2).text())
        layout.addRow("Student ID:", student_id_entry)

        contact_entry = QLineEdit(self.member_table.item(row, 4).text())
        layout.addRow("Contact:", contact_entry)

        password_entry = QLineEdit()
        password_entry.setEchoMode(QLineEdit.Password)
        layout.addRow("New Password (optional):", password_entry)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addRow(buttons)

        if dialog.exec_() == QDialog.Accepted:
            name = name_entry.text()
            email = email_entry.text()
            student_id = student_id_entry.text()
            contact = contact_entry.text()
            password = password_entry.text()

            if not all([name, email, student_id]):
                QMessageBox.critical(self, "Error", "Required fields missing")
                return

            try:
                cur = self.conn.cursor()
                if password:
                    cur.execute("""
                        UPDATE users SET name = %s, email = %s, password_hash = crypt(%s, gen_salt('bf'))
                        WHERE id = (SELECT user_id FROM members WHERE id = %s)
                    """, (name, email, password, member_id))
                else:
                    cur.execute("""
                        UPDATE users SET name = %s, email = %s
                        WHERE id = (SELECT user_id FROM members WHERE id = %s)
                    """, (name, email, member_id))

                cur.execute("""
                    UPDATE members SET student_id = %s, contact = %s
                    WHERE id = %s
                """, (student_id, contact, member_id))
                self.conn.commit()
                cur.close()
                QMessageBox.information(self, "Success", "Member updated")
                self.load_all_members()
            except Exception as e:
                self.conn.rollback()
                QMessageBox.critical(self, "Error", f"Update failed: {e}")

    def delete_selected_member(self):
        row = self.member_table.currentRow()
        if row == -1:
            QMessageBox.critical(self, "Error", "Select a member to delete")
            return

        member_id = self.member_table.item(row, 0).text()
        reply = QMessageBox.question(self, "Confirm", "Delete this member?", QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            try:
                cur = self.conn.cursor()
                cur.execute("DELETE FROM members WHERE id = %s", (member_id,))
                self.conn.commit()
                cur.close()
                QMessageBox.information(self, "Success", "Member deleted")
                self.load_all_members()
            except Exception as e:
                self.conn.rollback()
                QMessageBox.critical(self, "Error", f"Delete failed: {e}")

    def show_manage_loans(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        label = QLabel("Manage Loans")
        layout.addWidget(label)

        self.loan_table = QTableWidget(0, 7)
        self.loan_table.setHorizontalHeaderLabels(
            ['ID', 'Book', 'Member', 'Borrow Date', 'Due Date', 'Return Date', 'Status'])
        self.loan_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.loan_table.verticalHeader().setDefaultSectionSize(100)  # Even larger row height
        self.loan_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)  # Stretch columns
        self.load_all_loans()
        layout.addWidget(self.loan_table)

        button_return = QPushButton("Mark Selected as Returned")
        button_return.clicked.connect(self.mark_returned)
        layout.addWidget(button_return)

        button_back = QPushButton("Back")
        button_back.clicked.connect(self.show_librarian_dashboard)
        layout.addWidget(button_back)

        self.setCentralWidget(page)

    def load_all_loans(self):
        try:
            cur = self.conn.cursor()
            cur.execute("""
                SELECT l.id, b.title, u.name, l.borrow_date, l.due_date, l.return_date, l.status
                FROM loans l
                JOIN books b ON l.book_id = b.id
                JOIN members m ON l.member_id = m.id
                JOIN users u ON m.user_id = u.id
                ORDER BY l.borrow_date DESC
            """)
            loans = cur.fetchall()
            cur.close()

            self.loan_table.setRowCount(len(loans))
            for i, loan in enumerate(loans):
                self.loan_table.setItem(i, 0, QTableWidgetItem(str(loan[0])))
                self.loan_table.setItem(i, 1, QTableWidgetItem(loan[1]))
                self.loan_table.setItem(i, 2, QTableWidgetItem(loan[2]))
                self.loan_table.setItem(i, 3, QTableWidgetItem(str(loan[3])))
                self.loan_table.setItem(i, 4, QTableWidgetItem(str(loan[4])))
                self.loan_table.setItem(i, 5, QTableWidgetItem(str(loan[5]) if loan[5] else ''))
                self.loan_table.setItem(i, 6, QTableWidgetItem(loan[6]))
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Load loans failed: {e}")

    def mark_returned(self):
        row = self.loan_table.currentRow()
        if row == -1:
            QMessageBox.critical(self, "Error", "Select a loan to return")
            return

        loan_id = self.loan_table.item(row, 0).text()
        status = self.loan_table.item(row, 6).text()
        if status == 'Returned':
            QMessageBox.information(self, "Info", "Already returned")
            return

        try:
            cur = self.conn.cursor()
            cur.execute("""
                UPDATE loans SET return_date = CURRENT_DATE, status = 'Returned'
                WHERE id = %s
                RETURNING book_id
            """, (loan_id,))
            book_id = cur.fetchone()[0]
            cur.execute("UPDATE books SET available = TRUE WHERE id = %s", (book_id,))
            self.conn.commit()
            cur.close()
            QMessageBox.information(self, "Success", "Loan returned")
            self.load_all_loans()
        except Exception as e:
            self.conn.rollback()
            QMessageBox.critical(self, "Error", f"Return failed: {e}")

    def show_manage_book_clubs(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        label = QLabel("Manage Book Clubs")
        layout.addWidget(label)

        self.club_table_admin = QTableWidget(0, 3)
        self.club_table_admin.setHorizontalHeaderLabels(['ID', 'Name', 'Description'])
        self.club_table_admin.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.club_table_admin.verticalHeader().setDefaultSectionSize(100)  # Even larger row height
        self.club_table_admin.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)  # Stretch columns
        self.load_all_clubs_admin()
        layout.addWidget(self.club_table_admin)

        btn_layout = QHBoxLayout()
        button_add = QPushButton("Add Club")
        button_add.clicked.connect(self.add_club_window)
        btn_layout.addWidget(button_add)

        button_edit = QPushButton("Edit Selected")
        button_edit.clicked.connect(self.edit_club_window)
        btn_layout.addWidget(button_edit)

        button_delete = QPushButton("Delete Selected")
        button_delete.clicked.connect(self.delete_selected_club)
        btn_layout.addWidget(button_delete)

        button_back = QPushButton("Back")
        button_back.clicked.connect(self.show_librarian_dashboard)
        btn_layout.addWidget(button_back)
        layout.addLayout(btn_layout)

        self.setCentralWidget(page)

    def load_all_clubs_admin(self):
        clubs = self.get_all_book_clubs()
        self.club_table_admin.setRowCount(len(clubs))
        for i, club in enumerate(clubs):
            self.club_table_admin.setItem(i, 0, QTableWidgetItem(str(club['id'])))
            self.club_table_admin.setItem(i, 1, QTableWidgetItem(club['name']))
            self.club_table_admin.setItem(i, 2, QTableWidgetItem(club['description']))

    def add_club_window(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Add Book Club")
        dialog.resize(600, 400)  # Larger dialog
        layout = QFormLayout(dialog)

        name_entry = QLineEdit()
        layout.addRow("Name:", name_entry)

        desc_entry = QLineEdit()
        layout.addRow("Description:", desc_entry)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addRow(buttons)

        if dialog.exec_() == QDialog.Accepted:
            name = name_entry.text()
            desc = desc_entry.text()

            if not name:
                QMessageBox.critical(self, "Error", "Name required")
                return

            try:
                cur = self.conn.cursor()
                cur.execute("INSERT INTO book_clubs (name, description, created_by) VALUES (%s, %s, %s)",
                            (name, desc, self.current_user['id']))
                self.conn.commit()
                cur.close()
                QMessageBox.information(self, "Success", "Club added")
                self.load_all_clubs_admin()
            except Exception as e:
                self.conn.rollback()
                QMessageBox.critical(self, "Error", f"Add failed: {e}")

    def edit_club_window(self):
        row = self.club_table_admin.currentRow()
        if row == -1:
            QMessageBox.critical(self, "Error", "Select a club to edit")
            return

        club_id = self.club_table_admin.item(row, 0).text()

        dialog = QDialog(self)
        dialog.setWindowTitle("Edit Book Club")
        dialog.resize(600, 400)  # Larger dialog
        layout = QFormLayout(dialog)

        name_entry = QLineEdit(self.club_table_admin.item(row, 1).text())
        layout.addRow("Name:", name_entry)

        desc_entry = QLineEdit(self.club_table_admin.item(row, 2).text())
        layout.addRow("Description:", desc_entry)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addRow(buttons)

        if dialog.exec_() == QDialog.Accepted:
            name = name_entry.text()
            desc = desc_entry.text()

            if not name:
                QMessageBox.critical(self, "Error", "Name required")
                return

            try:
                cur = self.conn.cursor()
                cur.execute("UPDATE book_clubs SET name = %s, description = %s WHERE id = %s", (name, desc, club_id))
                self.conn.commit()
                cur.close()
                QMessageBox.information(self, "Success", "Club updated")
                self.load_all_clubs_admin()
            except Exception as e:
                self.conn.rollback()
                QMessageBox.critical(self, "Error", f"Update failed: {e}")

    def delete_selected_club(self):
        row = self.club_table_admin.currentRow()
        if row == -1:
            QMessageBox.critical(self, "Error", "Select a club to delete")
            return

        club_id = self.club_table_admin.item(row, 0).text()
        reply = QMessageBox.question(self, "Confirm", "Delete this club?", QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            try:
                cur = self.conn.cursor()
                cur.execute("DELETE FROM book_clubs WHERE id = %s", (club_id,))
                self.conn.commit()
                cur.close()
                QMessageBox.information(self, "Success", "Club deleted")
                self.load_all_clubs_admin()
            except Exception as e:
                self.conn.rollback()
                QMessageBox.critical(self, "Error", f"Delete failed: {e}")


if __name__ == "__main__":
    app = QApplication(sys.argv)

    qss = """
    QMainWindow, QDialog, QWidget {
        background-color: #001f3f;  /* Dark navy */
    }

    QLabel {
        color: #00ffff;  /* Cyan */
        font-family: "Arial", sans-serif;
        font-size: 28pt;  /* Much larger for visibility */
        font-weight: bold;
    }

    QPushButton {
        background-color: #301b4f;  /* Deep indigo */
        color: #ffffff;
        border: 2px solid #008080;  /* Teal */
        border-radius: 8px;  /* Rounded corners */
        padding: 20px 40px;  /* Larger padding */
        font-family: "Arial", sans-serif;
        font-size: 24pt;
        font-weight: bold;
        box-shadow: 0 0 5px rgba(0, 128, 128, 0.5);  /* Subtle glow */
        min-height: 70px;  /* Larger min height for buttons */
    }

    QPushButton:hover {
        border-color: #00ffff;  /* Cyan */
        background-color: #4b0082;  /* Lighter indigo */
        box-shadow: 0 0 10px rgba(0, 255, 255, 0.7);  /* Stronger glow on hover */
    }

    QLineEdit {
        background-color: #001f3f;  /* Dark navy */
        color: #00ffff;  /* Cyan */
        border: 2px solid #008080;  /* Teal */
        border-radius: 8px;  /* Rounded corners */
        padding: 15px;
        font-size: 24pt;
        box-shadow: 0 0 5px rgba(0, 128, 128, 0.5);  /* Subtle glow */
        min-height: 60px;  /* Larger input fields */
    }

    QTableWidget {
        background-color: #001f3f;  /* Dark navy */
        color: #00ffff;  /* Cyan */
        gridline-color: #008080;  /* Teal */
        alternate-background-color: #00264d;  /* Slightly lighter navy */
        font-size: 24pt;
        border: 2px solid #008080;  /* Teal border */
        border-radius: 8px;  /* Rounded corners */
        box-shadow: 0 0 5px rgba(0, 128, 128, 0.5);  /* Subtle glow */
    }

    QHeaderView::section {
        background-color: #301b4f;  /* Deep indigo */
        color: #ffffff;
        border: 1px solid #008080;  /* Teal */
        padding: 15px;
        font-size: 24pt;
        font-weight: bold;
        border-radius: 4px;  /* Slight rounding */
    }

    QTableWidget::item:selected {
        background-color: #008080;  /* Teal */
        color: #ffffff;
        
    }
    """
    app.setStyleSheet(qss)

    window = LibraryApp()
    window.show()
    sys.exit(app.exec_())