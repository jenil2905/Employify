from flask import Flask
from config import Config
from datetime import datetime, timedelta
from app import app, db, Quiz, Question, QuestionOption

def init_db():
    with app.app_context():
        # Check if we already have quizzes
        if Quiz.query.first():
            print("Database already contains quizzes. Skipping initialization.")
            return

        # Create Python Basics Quiz
        python_quiz = Quiz(
            title="Python Basics",
            description="Test your knowledge of Python fundamentals including variables, data types, and basic operations.",
            duration_minutes=30,
            category="Programming",
            difficulty_level="easy",
            total_marks=20,
            passing_marks=12
        )
        db.session.add(python_quiz)
        db.session.flush()

        # Questions for Python Quiz
        questions = [
            {
                "text": "What is the output of print(type(5))?",
                "type": "mcq",
                "marks": 4,
                "options": [
                    "<class 'int'>",
                    "<class 'str'>",
                    "<class 'float'>",
                    "<class 'number'>"
                ],
                "correct_option": 0
            },
            {
                "text": "Which of the following is a mutable data type in Python?",
                "type": "mcq",
                "marks": 4,
                "options": [
                    "string",
                    "tuple",
                    "list",
                    "int"
                ],
                "correct_option": 2
            },
            {
                "text": "What does the len() function return?",
                "type": "mcq",
                "marks": 4,
                "options": [
                    "The first element of a sequence",
                    "The last element of a sequence",
                    "The number of elements in a sequence",
                    "The sum of elements in a sequence"
                ],
                "correct_option": 2
            },
            {
                "text": "What is the result of 3 * 'abc'?",
                "type": "mcq",
                "marks": 4,
                "options": [
                    "abcabcabc",
                    "abc3",
                    "9",
                    "Error"
                ],
                "correct_option": 0
            },
            {
                "text": "How do you create an empty list in Python?",
                "type": "mcq",
                "marks": 4,
                "options": [
                    "list()",
                    "[]",
                    "Both A and B",
                    "None of the above"
                ],
                "correct_option": 2
            }
        ]

        # Add questions and options
        for q_data in questions:
            question = Question(
                quiz_id=python_quiz.id,
                question_text=q_data["text"],
                question_type=q_data["type"],
                marks=q_data["marks"]
            )
            db.session.add(question)
            db.session.flush()

            # Add options
            for i, option_text in enumerate(q_data["options"]):
                option = QuestionOption(
                    question_id=question.id,
                    option_text=option_text,
                    is_correct=(i == q_data["correct_option"])
                )
                db.session.add(option)
                db.session.flush()

        # Create Web Development Quiz
        web_quiz = Quiz(
            title="Web Development Fundamentals",
            description="Test your knowledge of HTML, CSS, and basic web concepts.",
            duration_minutes=45,
            category="Web Development",
            difficulty_level="medium",
            total_marks=25,
            passing_marks=15
        )
        db.session.add(web_quiz)
        db.session.flush()

        # Questions for Web Development Quiz
        web_questions = [
            {
                "text": "Which HTML tag is used to create a hyperlink?",
                "type": "mcq",
                "marks": 5,
                "options": [
                    "<link>",
                    "<a>",
                    "<href>",
                    "<url>"
                ],
                "correct_option": 1
            },
            {
                "text": "Which CSS property is used to change the text color?",
                "type": "mcq",
                "marks": 5,
                "options": [
                    "text-color",
                    "font-color",
                    "color",
                    "text-style"
                ],
                "correct_option": 2
            },
            {
                "text": "What does CSS stand for?",
                "type": "mcq",
                "marks": 5,
                "options": [
                    "Computer Style Sheets",
                    "Creative Style System",
                    "Cascading Style Sheets",
                    "Colorful Style Sheets"
                ],
                "correct_option": 2
            },
            {
                "text": "Which HTML tag is used for creating a table?",
                "type": "mcq",
                "marks": 5,
                "options": [
                    "<table>",
                    "<tab>",
                    "<tbl>",
                    "<grid>"
                ],
                "correct_option": 0
            },
            {
                "text": "What is the correct HTML element for the largest heading?",
                "type": "mcq",
                "marks": 5,
                "options": [
                    "<heading>",
                    "<h6>",
                    "<head>",
                    "<h1>"
                ],
                "correct_option": 3
            }
        ]

        # Add web development questions and options
        for q_data in web_questions:
            question = Question(
                quiz_id=web_quiz.id,
                question_text=q_data["text"],
                question_type=q_data["type"],
                marks=q_data["marks"]
            )
            db.session.add(question)
            db.session.flush()

            # Add options
            for i, option_text in enumerate(q_data["options"]):
                option = QuestionOption(
                    question_id=question.id,
                    option_text=option_text,
                    is_correct=(i == q_data["correct_option"])
                )
                db.session.add(option)
                db.session.flush()

        # Commit all changes
        db.session.commit()
        print("Database initialized with sample quizzes!")

if __name__ == "__main__":
    init_db()
