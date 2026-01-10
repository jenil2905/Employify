from app import app, db, Quiz, Question, QuestionOption

def create_sample_quizzes():
    with app.app_context():
        # Python Basics Quiz
        python_quiz = Quiz(
            title="Python Basics",
            description="Test your knowledge of Python fundamentals",
            duration_minutes=30,
            category="Programming",
            difficulty_level="Basic",
            total_marks=50,
            passing_marks=30
        )
        db.session.add(python_quiz)
        db.session.commit()

        # Question 1
        q1 = Question(
            quiz_id=python_quiz.id,
            question_text="What is Python?",
            question_type="mcq",
            marks=10
        )
        db.session.add(q1)
        db.session.commit()

        q1_options = [
            QuestionOption(question_id=q1.id, option_text="A programming language", is_correct=True),
            QuestionOption(question_id=q1.id, option_text="A snake", is_correct=False),
            QuestionOption(question_id=q1.id, option_text="A database", is_correct=False),
            QuestionOption(question_id=q1.id, option_text="An operating system", is_correct=False)
        ]
        db.session.bulk_save_objects(q1_options)

        # Question 2
        q2 = Question(
            quiz_id=python_quiz.id,
            question_text="Which of these is a valid Python variable name?",
            question_type="mcq",
            marks=10
        )
        db.session.add(q2)
        db.session.commit()

        q2_options = [
            QuestionOption(question_id=q2.id, option_text="my_variable", is_correct=True),
            QuestionOption(question_id=q2.id, option_text="2variable", is_correct=False),
            QuestionOption(question_id=q2.id, option_text="my variable", is_correct=False),
            QuestionOption(question_id=q2.id, option_text="class", is_correct=False)
        ]
        db.session.bulk_save_objects(q2_options)

        # Web Development Quiz
        web_quiz = Quiz(
            title="Web Development Basics",
            description="Test your knowledge of web development fundamentals",
            duration_minutes=45,
            category="Web Development",
            difficulty_level="Intermediate",
            total_marks=100,
            passing_marks=60
        )
        db.session.add(web_quiz)
        db.session.commit()

        # Question 1
        q3 = Question(
            quiz_id=web_quiz.id,
            question_text="What does HTML stand for?",
            question_type="mcq",
            marks=20
        )
        db.session.add(q3)
        db.session.commit()

        q3_options = [
            QuestionOption(question_id=q3.id, option_text="Hyper Text Markup Language", is_correct=True),
            QuestionOption(question_id=q3.id, option_text="High Tech Modern Language", is_correct=False),
            QuestionOption(question_id=q3.id, option_text="Hyper Transfer Markup Language", is_correct=False),
            QuestionOption(question_id=q3.id, option_text="Home Tool Markup Language", is_correct=False)
        ]
        db.session.bulk_save_objects(q3_options)

        # Question 2
        q4 = Question(
            quiz_id=web_quiz.id,
            question_text="Which tag is used to create a hyperlink in HTML?",
            question_type="mcq",
            marks=20
        )
        db.session.add(q4)
        db.session.commit()

        q4_options = [
            QuestionOption(question_id=q4.id, option_text="<a>", is_correct=True),
            QuestionOption(question_id=q4.id, option_text="<link>", is_correct=False),
            QuestionOption(question_id=q4.id, option_text="<href>", is_correct=False),
            QuestionOption(question_id=q4.id, option_text="<url>", is_correct=False)
        ]
        db.session.bulk_save_objects(q4_options)

        db.session.commit()
        print("Sample quizzes created successfully!")

if __name__ == "__main__":
    create_sample_quizzes() 