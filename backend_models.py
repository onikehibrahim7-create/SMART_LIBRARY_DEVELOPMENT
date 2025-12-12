"""
SmartLibrary Application - Backend Models
Object-Oriented Design with Database Integration
"""

import psycopg2
from psycopg2.extras import RealDictCursor
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import bcrypt


class DatabaseConnection:
    """Singleton database connection manager"""
    _instance = None
    _connection = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(DatabaseConnection, cls).__new__(cls)
        return cls._instance

    def connect(self, dbname="smartlibrary", user="postgres", password="borntokillb2k,",
                host="localhost", port="5432"):
        """Establish database connection"""
        try:
            self._connection = psycopg2.connect(
                dbname=dbname,
                user=user,
                password=password,
                host=host,
                port=port,
                cursor_factory=RealDictCursor
            )
            return self._connection
        except Exception as e:
            raise Exception(f"Database connection failed: {e}")

    def get_connection(self):
        """Get existing connection or create new one"""
        if self._connection is None or self._connection.closed:
            return self.connect()
        return self._connection

    def close(self):
        """Close database connection"""
        if self._connection and not self._connection.closed:
            self._connection.close()


class User:
    """Base User class implementing encapsulation and inheritance"""

    def __init__(self, user_id=None, username=None, password=None, email=None,
                 full_name=None, phone=None, role_id=None, is_active=True):
        self._user_id = user_id
        self._username = username
        self._password_hash = self._hash_password(password) if password else None
        self._email = email
        self._full_name = full_name
        self._phone = phone
        self._role_id = role_id
        self._is_active = is_active
        self._db = DatabaseConnection().get_connection()

    # Encapsulation: Getters and Setters
    @property
    def user_id(self):
        return self._user_id

    @property
    def username(self):
        return self._username

    @property
    def email(self):
        return self._email

    @property
    def full_name(self):
        return self._full_name

    @full_name.setter
    def full_name(self, value):
        self._full_name = value

    @property
    def is_active(self):
        return self._is_active

    @is_active.setter
    def is_active(self, value):
        self._is_active = value

    @staticmethod
    def _hash_password(password: str) -> str:
        """Hash password using bcrypt"""
        return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

    def verify_password(self, password: str) -> bool:
        """Verify password against hash"""
        return bcrypt.checkpw(password.encode('utf-8'), self._password_hash.encode('utf-8'))

    def save(self):
        """Save user to database"""
        cursor = self._db.cursor()
        try:
            if self._user_id is None:
                cursor.execute("""
                    INSERT INTO users (username, password_hash, email, full_name, phone, role_id, is_active)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    RETURNING user_id
                """, (self._username, self._password_hash, self._email, self._full_name,
                      self._phone, self._role_id, self._is_active))
                self._user_id = cursor.fetchone()['user_id']
            else:
                cursor.execute("""
                    UPDATE users 
                    SET full_name = %s, phone = %s, is_active = %s, updated_at = CURRENT_TIMESTAMP
                    WHERE user_id = %s
                """, (self._full_name, self._phone, self._is_active, self._user_id))
            self._db.commit()
            return self._user_id
        except Exception as e:
            self._db.rollback()
            raise Exception(f"Failed to save user: {e}")
        finally:
            cursor.close()

    @classmethod
    def authenticate(cls, username: str, password: str):
        """Authenticate user and return appropriate subclass instance"""
        db = DatabaseConnection().get_connection()
        cursor = db.cursor()
        try:
            # First check if user exists
            cursor.execute("""
                SELECT u.user_id, u.username, u.password_hash, u.email, u.full_name, 
                       u.phone, u.role_id, u.is_active, r.role_name 
                FROM users u 
                JOIN role r ON u.role_id = r.role_id 
                WHERE u.username = %s AND u.is_active = TRUE
            """, (username,))

            user_data = cursor.fetchone()

            # DEBUG
            print(f"🔍 DEBUG: Looking for username: '{username}'")
            print(f"🔍 DEBUG: Query executed successfully")
            print(f"🔍 DEBUG: user_data is None: {user_data is None}")

            if user_data:
                print(f"🔍 DEBUG: Found user!")
                print(f"🔍 DEBUG: Username from DB: '{user_data['username']}'")
                print(f"🔍 DEBUG: Role: {user_data['role_name']}")
                print(f"🔍 DEBUG: Is Active: {user_data['is_active']}")
                print(f"🔍 DEBUG: Password hash length: {len(user_data['password_hash'])}")
            else:
                print(f"🔍 DEBUG: No user found!")
                print(f"🔍 DEBUG: Checking database connection...")
                cursor.execute("SELECT COUNT(*) as count FROM users")
                count = cursor.fetchone()
                print(f"🔍 DEBUG: Total users in database: {count['count']}")
                return None

            # Verify password
            try:
                import bcrypt
                password_bytes = password.encode('utf-8')
                hash_bytes = user_data['password_hash'].encode('utf-8')

                print(f"🔍 DEBUG: Testing password...")
                password_valid = bcrypt.checkpw(password_bytes, hash_bytes)
                print(f"🔍 DEBUG: Password valid: {password_valid}")

                if not password_valid:
                    print(f"🔍 DEBUG: Password verification FAILED")
                    return None

            except Exception as e:
                print(f"🔍 DEBUG: Password verification error: {e}")
                return None

            # Return appropriate subclass based on role
            print(f"🔍 DEBUG: Authentication successful! Creating user object...")

            if user_data['role_name'] in ['Librarian', 'Admin']:
                return Librarian.get_by_user_id(user_data['user_id'])
            elif user_data['role_name'] == 'Member':
                return Member.get_by_user_id(user_data['user_id'])

            print(f"🔍 DEBUG: Unknown role: {user_data['role_name']}")
            return None

        except Exception as e:
            print(f"🔍 DEBUG: Exception in authenticate: {e}")
            import traceback
            traceback.print_exc()
            return None
        finally:
            cursor.close()


class Member(User):
    """Member class - inherits from User"""

    def __init__(self, user_id=None, username=None, password=None, email=None,
                 full_name=None, phone=None, student_id=None, faculty=None,
                 program=None, year_of_study=None, **kwargs):
        super().__init__(user_id, username, password, email, full_name, phone, role_id=3)
        self._member_id = kwargs.get('member_id')
        self._student_id = student_id
        self._faculty = faculty
        self._program = program
        self._year_of_study = year_of_study
        self._max_books_allowed = kwargs.get('max_books_allowed', 5)
        self._current_books_borrowed = kwargs.get('current_books_borrowed', 0)
        self._total_fines = kwargs.get('total_fines', 0.00)

    @property
    def member_id(self):
        return self._member_id

    @property
    def student_id(self):
        return self._student_id

    @property
    def current_books_borrowed(self):
        return self._current_books_borrowed

    @property
    def total_fines(self):
        return self._total_fines

    def can_borrow(self) -> bool:
        """Check if member can borrow more books"""
        return self._current_books_borrowed < self._max_books_allowed and self._total_fines == 0

    def save(self):
        """Save member to database"""
        user_id = super().save()
        cursor = self._db.cursor()
        try:
            if self._member_id is None:
                cursor.execute("""
                    INSERT INTO member (user_id, student_id, faculty, program, year_of_study)
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING member_id
                """, (user_id, self._student_id, self._faculty, self._program, self._year_of_study))
                self._member_id = cursor.fetchone()['member_id']
            else:
                cursor.execute("""
                    UPDATE member 
                    SET faculty = %s, program = %s, year_of_study = %s
                    WHERE member_id = %s
                """, (self._faculty, self._program, self._year_of_study, self._member_id))
            self._db.commit()
            return self._member_id
        except Exception as e:
            self._db.rollback()
            raise Exception(f"Failed to save member: {e}")
        finally:
            cursor.close()

    @classmethod
    def get_by_user_id(cls, user_id: int):
        """Retrieve librarian by user_id"""
        db = DatabaseConnection().get_connection()
        cursor = db.cursor()
        try:
            print(f"🔍 Getting librarian for user_id: {user_id}")

            cursor.execute("""
                SELECT u.*, l.* 
                FROM users u 
                JOIN librarian l ON u.user_id = l.user_id 
                WHERE u.user_id = %s
            """, (user_id,))

            data = cursor.fetchone()

            print(f"🔍 Librarian data retrieved: {data is not None}")

            if data:
                print(f"🔍 Creating Librarian object...")
                librarian = cls(
                    user_id=data['user_id'],
                    username=data['username'],
                    email=data['email'],
                    full_name=data['full_name'],
                    phone=data['phone'],
                    employee_id=data['employee_id'],
                    department=data['department'],
                    librarian_id=data['librarian_id'],
                    can_manage_users=data['can_manage_users'],
                    can_manage_books=data['can_manage_books']
                )
                librarian._password_hash = data['password_hash']
                librarian._is_active = data['is_active']
                print(f"✅ Librarian object created successfully!")
                return librarian
            else:
                print(f"❌ No librarian data found for user_id: {user_id}")
                return None
        except Exception as e:
            print(f"❌ Error in get_by_user_id: {e}")
            import traceback
            traceback.print_exc()
            return None
        finally:
            cursor.close()

    def get_active_loans(self) -> List[Dict]:
        """Get all active loans for this member"""
        cursor = self._db.cursor()
        try:
            cursor.execute("""
                SELECT l.*, b.title, b.isbn 
                FROM loan l 
                JOIN book b ON l.book_id = b.book_id 
                WHERE l.member_id = %s AND l.status IN ('active', 'overdue')
                ORDER BY l.due_date
            """, (self._member_id,))
            return cursor.fetchall()
        finally:
            cursor.close()

    def get_loan_history(self) -> List[Dict]:
        """Get loan history for this member"""
        cursor = self._db.cursor()
        try:
            cursor.execute("""
                SELECT l.*, b.title, b.isbn 
                FROM loan l 
                JOIN book b ON l.book_id = b.book_id 
                WHERE l.member_id = %s 
                ORDER BY l.loan_date DESC
            """, (self._member_id,))
            return cursor.fetchall()
        finally:
            cursor.close()


class Librarian(User):
    """Librarian class - inherits from User"""

    def __init__(self, user_id=None, username=None, password=None, email=None,
                 full_name=None, phone=None, employee_id=None, department=None, **kwargs):
        super().__init__(user_id, username, password, email, full_name, phone, role_id=2)
        self._librarian_id = kwargs.get('librarian_id')
        self._employee_id = employee_id
        self._department = department
        self._can_manage_users = kwargs.get('can_manage_users', False)
        self._can_manage_books = kwargs.get('can_manage_books', True)

    @property
    def librarian_id(self):
        return self._librarian_id

    @property
    def employee_id(self):
        return self._employee_id

    def save(self):
        """Save librarian to database"""
        user_id = super().save()
        cursor = self._db.cursor()
        try:
            if self._librarian_id is None:
                cursor.execute("""
                    INSERT INTO librarian (user_id, employee_id, department, can_manage_users, can_manage_books)
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING librarian_id
                """, (user_id, self._employee_id, self._department,
                      self._can_manage_users, self._can_manage_books))
                self._librarian_id = cursor.fetchone()['librarian_id']
            else:
                cursor.execute("""
                    UPDATE librarian 
                    SET department = %s, can_manage_users = %s, can_manage_books = %s
                    WHERE librarian_id = %s
                """, (self._department, self._can_manage_users, self._can_manage_books, self._librarian_id))
            self._db.commit()
            return self._librarian_id
        except Exception as e:
            self._db.rollback()
            raise Exception(f"Failed to save librarian: {e}")
        finally:
            cursor.close()

    @classmethod
    def get_by_user_id(cls, user_id: int):
        """Retrieve librarian by user_id"""
        db = DatabaseConnection().get_connection()
        cursor = db.cursor()
        try:
            cursor.execute("""
                SELECT u.*, l.* 
                FROM users u 
                JOIN librarian l ON u.user_id = l.user_id 
                WHERE u.user_id = %s
            """, (user_id,))
            data = cursor.fetchone()
            if data:
                librarian = cls(
                    user_id=data['user_id'],
                    username=data['username'],
                    email=data['email'],
                    full_name=data['full_name'],
                    phone=data['phone'],
                    employee_id=data['employee_id'],
                    department=data['department'],
                    librarian_id=data['librarian_id'],
                    can_manage_users=data['can_manage_users'],
                    can_manage_books=data['can_manage_books']
                )
                librarian._password_hash = data['password_hash']
                return librarian
            return None
        finally:
            cursor.close()


class Book:
    """Book class with CRUD operations"""

    def __init__(self, book_id=None, isbn=None, title=None, publisher=None,
                 publication_year=None, category=None, total_copies=1,
                 available_copies=1, shelf_location=None, description=None):
        self._book_id = book_id
        self._isbn = isbn
        self._title = title
        self._publisher = publisher
        self._publication_year = publication_year
        self._category = category
        self._total_copies = total_copies
        self._available_copies = available_copies
        self._shelf_location = shelf_location
        self._description = description
        self._is_active = True
        self._db = DatabaseConnection().get_connection()
        self._authors = []

    @property
    def book_id(self):
        return self._book_id

    @property
    def title(self):
        return self._title

    @property
    def isbn(self):
        return self._isbn

    @property
    def available_copies(self):
        return self._available_copies

    def is_available(self) -> bool:
        """Check if book is available for borrowing"""
        return self._available_copies > 0 and self._is_active

    def save(self):
        """Save book to database"""
        cursor = self._db.cursor()
        try:
            if self._book_id is None:
                cursor.execute("""
                    INSERT INTO book (isbn, title, publisher, publication_year, category,
                                     total_copies, available_copies, shelf_location, description)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING book_id
                """, (self._isbn, self._title, self._publisher, self._publication_year,
                      self._category, self._total_copies, self._available_copies,
                      self._shelf_location, self._description))
                self._book_id = cursor.fetchone()['book_id']
            else:
                cursor.execute("""
                    UPDATE book 
                    SET title = %s, publisher = %s, publication_year = %s, category = %s,
                        total_copies = %s, shelf_location = %s, description = %s,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE book_id = %s
                """, (self._title, self._publisher, self._publication_year, self._category,
                      self._total_copies, self._shelf_location, self._description, self._book_id))
            self._db.commit()
            return self._book_id
        except Exception as e:
            self._db.rollback()
            raise Exception(f"Failed to save book: {e}")
        finally:
            cursor.close()

    def add_author(self, author_id: int):
        """Link book with author"""
        cursor = self._db.cursor()
        try:
            cursor.execute("""
                INSERT INTO book_author (book_id, author_id)
                VALUES (%s, %s)
                ON CONFLICT DO NOTHING
            """, (self._book_id, author_id))
            self._db.commit()
        except Exception as e:
            self._db.rollback()
            raise Exception(f"Failed to add author: {e}")
        finally:
            cursor.close()

    @classmethod
    def search(cls, query: str = None, category: str = None) -> List['Book']:
        """Search books by title, ISBN, or category"""
        db = DatabaseConnection().get_connection()
        cursor = db.cursor()
        try:
            sql = """
                SELECT DISTINCT b.*, STRING_AGG(a.author_name, ', ') as authors
                FROM book b
                LEFT JOIN book_author ba ON b.book_id = ba.book_id
                LEFT JOIN author a ON ba.author_id = a.author_id
                WHERE b.is_active = TRUE
            """
            params = []

            if query:
                sql += " AND (b.title ILIKE %s OR b.isbn ILIKE %s)"
                params.extend([f'%{query}%', f'%{query}%'])

            if category:
                sql += " AND b.category = %s"
                params.append(category)

            sql += " GROUP BY b.book_id ORDER BY b.title"

            cursor.execute(sql, params)
            results = cursor.fetchall()

            books = []
            for row in results:
                book = cls(
                    book_id=row['book_id'],
                    isbn=row['isbn'],
                    title=row['title'],
                    publisher=row['publisher'],
                    publication_year=row['publication_year'],
                    category=row['category'],
                    total_copies=row['total_copies'],
                    available_copies=row['available_copies'],
                    shelf_location=row['shelf_location'],
                    description=row['description']
                )
                book._authors = row['authors'].split(', ') if row['authors'] else []
                books.append(book)

            return books
        finally:
            cursor.close()

    def to_dict(self) -> Dict:
        """Convert book to dictionary"""
        return {
            'book_id': self._book_id,
            'isbn': self._isbn,
            'title': self._title,
            'publisher': self._publisher,
            'publication_year': self._publication_year,
            'category': self._category,
            'total_copies': self._total_copies,
            'available_copies': self._available_copies,
            'shelf_location': self._shelf_location,
            'authors': self._authors
        }


class Loan:
    """Loan class for managing book borrowing"""

    def __init__(self, loan_id=None, book_id=None, member_id=None,
                 loan_date=None, due_date=None, status='active'):
        self._loan_id = loan_id
        self._book_id = book_id
        self._member_id = member_id
        self._loan_date = loan_date or datetime.now().date()
        self._due_date = due_date or (self._loan_date + timedelta(days=7))
        self._return_date = None
        self._status = status
        self._fine_amount = 0.00
        self._db = DatabaseConnection().get_connection()

    @property
    def loan_id(self):
        return self._loan_id

    @property
    def status(self):
        return self._status

    def save(self):
        """Save loan to database"""
        cursor = self._db.cursor()
        try:
            if self._loan_id is None:
                cursor.execute("""
                    INSERT INTO loan (book_id, member_id, loan_date, due_date, status)
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING loan_id
                """, (self._book_id, self._member_id, self._loan_date,
                      self._due_date, self._status))
                self._loan_id = cursor.fetchone()['loan_id']
            else:
                cursor.execute("""
                    UPDATE loan 
                    SET return_date = %s, status = %s, fine_amount = %s
                    WHERE loan_id = %s
                """, (self._return_date, self._status, self._fine_amount, self._loan_id))
            self._db.commit()
            return self._loan_id
        except Exception as e:
            self._db.rollback()
            raise Exception(f"Failed to save loan: {e}")
        finally:
            cursor.close()

    def return_book(self):
        """Process book return"""
        self._return_date = datetime.now().date()
        self._status = 'returned'

        # Calculate fine if overdue
        if self._return_date > self._due_date:
            days_overdue = (self._return_date - self._due_date).days
            self._fine_amount = days_overdue * 0.50

        self.save()
        return self._fine_amount

    @classmethod
    def create_loan(cls, book_id: int, member_id: int):
        """Create a new loan"""
        # Verify book availability
        db = DatabaseConnection().get_connection()
        cursor = db.cursor()
        try:
            cursor.execute("SELECT available_copies FROM book WHERE book_id = %s", (book_id,))
            book = cursor.fetchone()
            if not book or book['available_copies'] <= 0:
                raise Exception("Book not available")

            # Verify member can borrow
            cursor.execute("""
                SELECT current_books_borrowed, max_books_allowed, total_fines 
                FROM member WHERE member_id = %s
            """, (member_id,))
            member = cursor.fetchone()
            if not member:
                raise Exception("Member not found")
            if member['current_books_borrowed'] >= member['max_books_allowed']:
                raise Exception("Member has reached borrowing limit")
            if member['total_fines'] > 0:
                raise Exception("Member has outstanding fines")

            # Create loan
            loan = cls(book_id=book_id, member_id=member_id)
            loan.save()
            return loan
        finally:
            cursor.close()


class BookClub:
    """BookClub class for managing reading clubs"""

    def __init__(self, club_id=None, club_name=None, description=None,
                 created_by=None, meeting_schedule=None, max_members=50):
        self._club_id = club_id
        self._club_name = club_name
        self._description = description
        self._created_by = created_by
        self._meeting_schedule = meeting_schedule
        self._max_members = max_members
        self._current_members = 0
        self._is_active = True
        self._db = DatabaseConnection().get_connection()

    @property
    def club_id(self):
        return self._club_id

    @property
    def club_name(self):
        return self._club_name

    def save(self):
        """Save book club to database"""
        cursor = self._db.cursor()
        try:
            if self._club_id is None:
                cursor.execute("""
                    INSERT INTO book_club (club_name, description, created_by, 
                                          meeting_schedule, max_members)
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING club_id
                """, (self._club_name, self._description, self._created_by,
                      self._meeting_schedule, self._max_members))
                self._club_id = cursor.fetchone()['club_id']
            else:
                cursor.execute("""
                    UPDATE book_club 
                    SET description = %s, meeting_schedule = %s, is_active = %s
                    WHERE club_id = %s
                """, (self._description, self._meeting_schedule, self._is_active, self._club_id))
            self._db.commit()
            return self._club_id
        except Exception as e:
            self._db.rollback()
            raise Exception(f"Failed to save book club: {e}")
        finally:
            cursor.close()

    def add_member(self, member_id: int):
        """Add member to book club"""
        cursor = self._db.cursor()
        try:
            cursor.execute("""
                INSERT INTO book_club_member (club_id, member_id)
                VALUES (%s, %s)
            """, (self._club_id, member_id))
            cursor.execute("""
                UPDATE book_club SET current_members = current_members + 1
                WHERE club_id = %s
            """, (self._club_id,))
            self._db.commit()
        except Exception as e:
            self._db.rollback()
            raise Exception(f"Failed to add member to club: {e}")
        finally:
            cursor.close()

    @classmethod
    def get_all_clubs(cls) -> List['BookClub']:
        """Get all active book clubs"""
        db = DatabaseConnection().get_connection()
        cursor = db.cursor()
        try:
            cursor.execute("""
                SELECT * FROM book_club 
                WHERE is_active = TRUE 
                ORDER BY club_name
            """)
            results = cursor.fetchall()
            clubs = []
            for row in results:
                club = cls(
                    club_id=row['club_id'],
                    club_name=row['club_name'],
                    description=row['description'],
                    created_by=row['created_by'],
                    meeting_schedule=row['meeting_schedule'],
                    max_members=row['max_members']
                )
                club._current_members = row['current_members']
                clubs.append(club)
            return clubs
        finally:
            cursor.close()